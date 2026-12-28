import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException

import app.database as db
from app.main import (
    Envio,
    LoginRH,
    SolicitacaoCodigo,
    login_rh,
    responder,
    resultados,
    solicitar_codigo,
)


class TestPesquisa(unittest.TestCase):
    def test_fluxo_completo(self):
        with tempfile.TemporaryDirectory() as tmp:
            banco_teste = Path(tmp) / "empresa_test.db"
            shutil.copy(db.CAMINHO, banco_teste)
            caminho_original = db.CAMINHO
            db.CAMINHO = banco_teste
            try:
                # 1. Matrícula inexistente
                with self.assertRaises(HTTPException) as ctx:
                    solicitar_codigo(SolicitacaoCodigo(matricula="00000"))
                self.assertEqual(ctx.exception.status_code, 404)

                # Buscar uma matrícula válida que ainda não respondeu
                con = db.conectar()
                mat = str(con.execute(
                    "SELECT matricula FROM funcionarios WHERE matricula NOT IN (SELECT matricula FROM participacoes) LIMIT 1"
                ).fetchone()[0])
                con.close()

                # 2. Solicitar código para matrícula válida
                r = solicitar_codigo(SolicitacaoCodigo(matricula=mat))
                self.assertIn("Código enviado", r["mensagem"])

                con = db.conectar()
                codigo = con.execute("SELECT codigo FROM codigos WHERE matricula = ?", (mat,)).fetchone()[0]
                con.close()

                respostas = {
                    "q2": "1 a 3 anos",
                    "q3": 4,
                    "q4": 5,
                    "q5": 4,
                    "q6": 3,
                    "q7": "Ambiente e colegas",
                    "q8": "Ótimo ambiente",
                }

                # 3. Código inválido retorna 401
                with self.assertRaises(HTTPException) as ctx:
                    responder(Envio(matricula=mat, codigo="999999", respostas=respostas))
                self.assertEqual(ctx.exception.status_code, 401)

                # 4. Envio válido
                r = responder(Envio(matricula=mat, codigo=codigo, respostas=respostas))
                self.assertEqual(r["mensagem"], "Resposta registrada")

                # 5. Envio duplicado retorna 409
                with self.assertRaises(HTTPException) as ctx:
                    responder(Envio(matricula=mat, codigo=codigo, respostas=respostas))
                self.assertEqual(ctx.exception.status_code, 409)

                # 6. Resultados sem token retorna 401
                with self.assertRaises(HTTPException) as ctx:
                    resultados(authorization=None)
                self.assertEqual(ctx.exception.status_code, 401)

                # 7. Login RH e consulta de resultados
                token = login_rh(LoginRH(senha="cedisa123"))["token"]
                res = resultados(authorization=f"Bearer {token}")
                self.assertGreaterEqual(res["total"], 1)
            finally:
                db.CAMINHO = caminho_original


if __name__ == "__main__":
    unittest.main()
