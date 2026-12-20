"""Motor antifraude: avalia, grava a transferencia e registra os alertas."""

from regras import avaliar, classificar


def processar_transferencia(conn, tx):
    """Avalia uma transferencia, grava no banco e devolve o resultado."""
    campos_obrigatorios = ("cliente_id", "valor_centavos", "cidade", "dispositivo_id", "conta_destino")
    ausentes = [campo for campo in campos_obrigatorios if campo not in tx or tx[campo] in (None, "")]
    if ausentes:
        raise ValueError("Campos obrigatorios ausentes: " + ", ".join(ausentes))
    if not isinstance(tx["valor_centavos"], int) or tx["valor_centavos"] <= 0:
        raise ValueError("O valor da transferencia deve ser um inteiro positivo em centavos.")

    with conn.cursor() as cursor:
        cursor.execute("SELECT id, cidade_base FROM clientes WHERE id = %s", (tx["cliente_id"],))
        if not cursor.fetchone():
            raise ValueError("Cliente nao encontrado.")

    score, alertas = avaliar(conn, tx)
    status = classificar(score)

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO transferencias
                    (cliente_id, valor_centavos, cidade, dispositivo_id,
                     conta_destino, score_risco, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    tx["cliente_id"],
                    tx["valor_centavos"],
                    tx["cidade"].strip(),
                    tx["dispositivo_id"].strip(),
                    tx["conta_destino"].strip(),
                    score,
                    status,
                ),
            )
            transferencia_id = cursor.lastrowid

            for regra, pontos, detalhe in alertas:
                cursor.execute(
                    """
                    INSERT INTO alertas_fraude (transferencia_id, regra, pontos, detalhe)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (transferencia_id, regra, pontos, detalhe),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return {
        "id": transferencia_id,
        "score": score,
        "status": status,
        "alertas": alertas,
    }


def listar_transferencias(conn, limite: int = 20):
    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT * FROM vw_transferencias_risco LIMIT %s",
            (limite,),
        )
        return cursor.fetchall()


def listar_clientes(conn):
    with conn.cursor() as cursor:
        cursor.execute("SELECT id, nome, cidade_base FROM clientes ORDER BY id")
        return cursor.fetchall()


def resumo_por_status(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT status, COUNT(*) AS total, AVG(score_risco) AS score_medio "
            "FROM transferencias GROUP BY status"
        )
        return cursor.fetchall()
