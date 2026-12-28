import json
import sqlite3
import time
import uuid
from pathlib import Path

# Nota: o empresa.db inclui respostas fictícias de demonstração nas tabelas participacoes e respostas.
CAMINHO = Path(__file__).parent.parent / "empresa.db"

def conectar():
    return sqlite3.connect(CAMINHO)

def criar_tabelas():
    with conectar() as con:
        # quem já respondeu (separada de respostas para não vincular matrícula ao conteúdo)
        con.execute("""
            CREATE TABLE IF NOT EXISTS participacoes (
                matricula TEXT PRIMARY KEY
            ) WITHOUT ROWID
        """)
        # o que foi respondido; UUID + WITHOUT ROWID evitam ordem sequencial de chegada
        con.execute("""
            CREATE TABLE IF NOT EXISTS respostas (
                id TEXT PRIMARY KEY,
                setor TEXT NOT NULL,
                dados TEXT NOT NULL
            ) WITHOUT ROWID
        """)
        # códigos temporários enviados por e-mail (com timestamp para expiração)
        con.execute("""
            CREATE TABLE IF NOT EXISTS codigos (
                matricula TEXT PRIMARY KEY,
                codigo TEXT NOT NULL,
                criado_em INTEGER NOT NULL DEFAULT 0
            ) WITHOUT ROWID
        """)

def buscar_funcionario(matricula):
    """Devolve (matricula, setor, email) ou None se não existir."""
    con = conectar()
    try:
        return con.execute(
            "SELECT matricula, setor, email FROM funcionarios WHERE matricula = ?",
            (matricula,),
        ).fetchone()
    finally:
        con.close()

def salvar_codigo(matricula, codigo):
    con = conectar()
    try:
        with con:
            con.execute(
                "INSERT OR REPLACE INTO codigos (matricula, codigo, criado_em) VALUES (?, ?, ?)",
                (matricula, codigo, int(time.time())),
            )
    finally:
        con.close()

def validar_codigo(matricula, codigo, validade_segundos=900):
    con = conectar()
    try:
        row = con.execute(
            "SELECT codigo, criado_em FROM codigos WHERE matricula = ?",
            (matricula,),
        ).fetchone()
        if row is None or row[0] != codigo:
            return False
        return (int(time.time()) - row[1]) <= validade_segundos
    finally:
        con.close()

def ja_respondeu(matricula):
    con = conectar()
    try:
        return con.execute(
            "SELECT 1 FROM participacoes WHERE matricula = ?",
            (matricula,),
        ).fetchone() is not None
    finally:
        con.close()

def registrar(matricula, setor, dados):
    """Grava nas duas tabelas: ou entram as duas, ou nenhuma."""
    con = conectar()
    try:
        with con:
            con.execute(
                "INSERT INTO participacoes (matricula) VALUES (?)",
                (matricula,),
            )
            con.execute(
                "INSERT INTO respostas (id, setor, dados) VALUES (?, ?, ?)",
                (str(uuid.uuid4()), setor, json.dumps(dados, ensure_ascii=False)),
            )
            con.execute("DELETE FROM codigos WHERE matricula = ?", (matricula,))
    finally:
        con.close()

def listar_respostas(setor=None):
    con = conectar()
    try:
        if setor:
            rows = con.execute(
                "SELECT setor, dados FROM respostas WHERE setor = ?",
                (setor,),
            ).fetchall()
        else:
            rows = con.execute("SELECT setor, dados FROM respostas").fetchall()
        return [(s, json.loads(d)) for s, d in rows]
    finally:
        con.close()