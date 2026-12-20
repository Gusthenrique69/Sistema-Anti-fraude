"""API Web do GH Bank conectando a interface ao motor antifraude."""

import bcrypt
import pathlib
from db import criar_estrutura, conectar
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from motor import listar_transferencias, processar_transferencia
from pydantic import BaseModel, Field

app = FastAPI(title="GH Bank - API Antifraude em Tempo Real")
PASTA_PROJETO = pathlib.Path(__file__).parent

# Libera chamadas do front-end da interface
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    """Confirma que o processo esta ativo."""
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def pagina_inicial():
    return FileResponse(PASTA_PROJETO / "index.html")


@app.get("/app.js", include_in_schema=False)
def arquivo_javascript():
    return FileResponse(PASTA_PROJETO / "app.js", media_type="application/javascript")


@app.get("/style.css", include_in_schema=False)
def arquivo_estilos():
    return FileResponse(PASTA_PROJETO / "style.css", media_type="text/css")


class LoginSchema(BaseModel):
    email: str = Field(..., min_length=3, max_length=100)
    senha: str = Field(..., min_length=6, max_length=128)


class RegistroSchema(BaseModel):
    nome: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=3, max_length=100)
    senha: str = Field(..., min_length=6, max_length=128)
    cidade_base: str = Field(..., min_length=2, max_length=100)


class TransferenciaSchema(BaseModel):
    cliente_id: int = Field(..., gt=0)
    valor_reais: float = Field(..., gt=0)
    cidade: str = Field(..., min_length=2, max_length=100)
    dispositivo_id: str = Field(..., min_length=2, max_length=50)
    conta_destino: str = Field(..., min_length=2, max_length=50)


@app.on_event("startup")
def iniciar_banco():
    criar_estrutura()


@app.post("/auth/login")
def login(dados: LoginSchema):
    """Autentica o operador do portal comparando o hash criptografado."""
    conn = conectar()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, nome, senha_hash FROM clientes WHERE email = %s",
                (dados.email.strip().lower(),),
            )
            usuario = cursor.fetchone()

        senha_valida = False
        if usuario:
            try:
                hash_senha = usuario["senha_hash"]
                if isinstance(hash_senha, str):
                    hash_senha = hash_senha.encode("utf-8")
                senha_valida = bcrypt.checkpw(dados.senha.encode("utf-8"), hash_senha)
            except (TypeError, ValueError):
                senha_valida = False

        if not usuario or not senha_valida:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="E-mail corporativo ou senha incorretos.",
            )
        return {"status": "sucesso", "operador": usuario["nome"], "cliente_id": usuario["id"]}
    finally:
        conn.close()


@app.post("/auth/registrar", status_code=status.HTTP_201_CREATED)
def registrar_cliente(dados: RegistroSchema):
    """Cria um novo cliente no sistema gerando um hash seguro para a senha."""
    salt = bcrypt.gensalt(rounds=12)
    senha_hash = bcrypt.hashpw(dados.senha.encode('utf-8'), salt).decode('utf-8')
    
    conn = conectar()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM clientes WHERE email = %s", (dados.email.strip().lower(),))
            if cursor.fetchone():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Este e-mail corporativo já está cadastrado."
                )
                
            sql = """
                INSERT INTO clientes (nome, email, senha_hash, score_credito, cidade_base)
                VALUES (%s, %s, %s, 500, %s)
            """
            cursor.execute(sql, (dados.nome.strip(), dados.email.strip().lower(), senha_hash, dados.cidade_base.strip()))
            conn.commit()
            
        return {"status": "sucesso", "mensagem": "Conta criada com sucesso!"}
        
    except HTTPException as http_err:
        raise http_err
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"Erro ao salvar no banco: {str(e)}")
    finally:
        conn.close()


@app.post("/transferencias/analisar")
def analisar_via_api(tx_web: TransferenciaSchema):
    """Recebe transações da interface web e submete ao motor de risco."""
    tx_formatada = {
        "cliente_id": tx_web.cliente_id,
        "valor_centavos": int(round(tx_web.valor_reais * 100)),
        "cidade": tx_web.cidade.strip(),
        "dispositivo_id": tx_web.dispositivo_id.strip(),
        "conta_destino": tx_web.conta_destino.strip(),
    }

    conn = conectar()
    try:
        resultado = processar_transferencia(conn, tx_formatada)
        return resultado
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro interno no motor: {str(e)}")
    finally:
        conn.close()


@app.get("/transferencias/logs")
def obter_logs(limite: int = 20):
    """Retorna o Livro de Registro de Transferências atualizado."""
    limite = max(1, min(limite, 100))
    conn = conectar()
    try:
        return listar_transferencias(conn, limite)
    finally:
        conn.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
