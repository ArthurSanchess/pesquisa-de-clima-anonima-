import hashlib
import hmac
import json
import os
import secrets
import smtplib
import sqlite3
from email.message import EmailMessage
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.database import (
    buscar_funcionario,
    criar_tabelas,
    ja_respondeu,
    listar_respostas,
    registrar,
    salvar_codigo,
    validar_codigo,
)

APP = Path(__file__).parent
QUESTIONARIO = APP.parent / "questionario.json"
RH_SENHA = os.environ.get("RH_SENHA", "cedisa123")
RH_SECRET = os.environ.get("RH_SECRET", RH_SENHA).encode("utf-8")
MIN_RESPOSTAS_SETOR = 5  # evita identificar pessoas em setores pequenos

def gerar_token_rh() -> str:
    nonce = secrets.token_hex(16)
    assinatura = hmac.new(RH_SECRET, nonce.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{nonce}.{assinatura}"

def validar_token_rh(token: str) -> bool:
    if "." not in token:
        return False
    nonce, assinatura = token.split(".", 1)
    esperado = hmac.new(RH_SECRET, nonce.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(assinatura, esperado)

criar_tabelas()
app = FastAPI()
app.mount("/static", StaticFiles(directory=APP / "static"), name="static")

class SolicitacaoCodigo(BaseModel):
    matricula: str

class Envio(BaseModel):
    matricula: str
    codigo: str
    respostas: dict

class LoginRH(BaseModel):
    senha: str

@app.get("/")
def pagina():
    return FileResponse(APP / "static" / "index.html")

@app.get("/api/questionario")
def questionario():
    return json.loads(QUESTIONARIO.read_text(encoding="utf-8"))

def validar(respostas):
    dados = {}
    for p in questionario():
        if p["id"] == "q1":  # o setor vem do cadastro
            continue
        valor = respostas.get(p["id"])
        if p["tipo"] == "escolha":
            valido = valor in p["opcoes"]
        elif p["tipo"] == "escala":
            valido = type(valor) is int and p["min"] <= valor <= p["max"]
        else:
            valor = valor or ""
            valido = isinstance(valor, str)
        if not valido:
            raise HTTPException(400, f"Resposta inválida em {p['id']}")
        dados[p["id"]] = valor
    return dados

def enviar_email_codigo(destino: str, codigo: str):
    host = os.environ.get("SMTP_HOST")
    if not host:
        print(f"[DEV] Código de verificação para {destino}: {codigo}")
        return
    porta = int(os.environ.get("SMTP_PORT", "587"))
    usuario = os.environ.get("SMTP_USER", "")
    senha = os.environ.get("SMTP_PASS", "")
    msg = EmailMessage()
    msg["Subject"] = "Código de acesso - Pesquisa de Clima CEDISA"
    msg["From"] = usuario or "pesquisa@cedisa.com.br"
    msg["To"] = destino
    msg.set_content(f"Seu código único para responder à pesquisa de clima é: {codigo}")
    with smtplib.SMTP(host, porta) as smtp:
        smtp.starttls()
        if usuario and senha:
            smtp.login(usuario, senha)
        smtp.send_message(msg)

@app.post("/api/codigo")
def solicitar_codigo(req: SolicitacaoCodigo):
    funcionario = buscar_funcionario(req.matricula.strip())
    if funcionario is None:
        raise HTTPException(404, "Matrícula não encontrada")
    matricula, _, email = funcionario
    if ja_respondeu(matricula):
        raise HTTPException(409, "Você já respondeu")
    codigo = f"{secrets.randbelow(1000000):06d}" if os.environ.get("SMTP_HOST") else "123456"
    salvar_codigo(str(matricula), codigo)
    enviar_email_codigo(email, codigo)
    parte, dominio = email.split("@", 1)
    mascarado = f"{parte[:2]}***@{dominio}"
    resposta = {"mensagem": f"Código enviado para {mascarado}"}
    if not os.environ.get("SMTP_HOST"):
        resposta["codigo_demo"] = codigo
    return resposta

@app.post("/api/respostas", status_code=201)
def responder(envio: Envio):
    funcionario = buscar_funcionario(envio.matricula.strip())
    if funcionario is None:
        raise HTTPException(404, "Matrícula não encontrada")
    matricula, setor, _ = funcionario
    if ja_respondeu(matricula):
        raise HTTPException(409, "Você já respondeu")
    if not validar_codigo(str(matricula), envio.codigo.strip()):
        raise HTTPException(401, "Código inválido ou não solicitado")
    dados = validar(envio.respostas)
    try:
        registrar(matricula, setor, dados)
    except sqlite3.IntegrityError:  # dois envios ao mesmo tempo
        raise HTTPException(409, "Você já respondeu")
    return {"mensagem": "Resposta registrada"}

@app.post("/api/rh/login")
def login_rh(body: LoginRH):
    if body.senha != RH_SENHA:
        raise HTTPException(401, "Senha incorreta")
    return {"token": gerar_token_rh()}

@app.get("/rh")
def pagina_rh():
    return FileResponse(APP / "static" / "rh.html")

@app.get("/api/resultados")
def resultados(setor: str | None = None, authorization: str | None = Header(default=None)):
    token = (authorization or "").removeprefix("Bearer ").strip()
    if not validar_token_rh(token):
        raise HTTPException(401, "Não autorizado")
    perguntas = questionario()
    setores = next((p["opcoes"] for p in perguntas if p["id"] == "q1"), [])
    registros = listar_respostas(setor if setor else None)
    total = len(registros)

    if setor and total < MIN_RESPOSTAS_SETOR:
        return {
            "setor": setor,
            "total": total,
            "oculto": True,
            "mensagem": f"Resultados ocultos: mínimo de {MIN_RESPOSTAS_SETOR} respostas para preservar o anonimato.",
            "setores": setores,
            "perguntas": [],
        }

    resumo = []
    for p in perguntas:
        if p["id"] == "q1":
            continue
        item = {"id": p["id"], "texto": p["texto"], "tipo": p["tipo"]}
        valores = [dados.get(p["id"]) for _, dados in registros if p["id"] in dados]

        if p["tipo"] == "escala":
            dist = {str(i): 0 for i in range(p["min"], p["max"] + 1)}
            soma = 0
            for v in valores:
                if isinstance(v, int) and p["min"] <= v <= p["max"]:
                    dist[str(v)] += 1
                    soma += v
            item["media"] = round(soma / len(valores), 2) if valores else None
            item["distribuicao"] = dist
        elif p["tipo"] == "escolha":
            contagem = {op: 0 for op in p["opcoes"]}
            for v in valores:
                if v in contagem:
                    contagem[v] += 1
            item["contagem"] = contagem
        else:
            item["respostas"] = [v for v in valores if isinstance(v, str) and v.strip()]

        resumo.append(item)

    return {
        "setor": setor or "Geral",
        "total": total,
        "setores": setores,
        "perguntas": resumo,
    }