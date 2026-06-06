import io
import os
import sqlite3
import csv
from datetime import datetime
from flask import Flask, make_response, redirect, render_template, request, url_for, session

BASE_DIR = "/home/Santhy"
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
DB_FILE = os.path.join(BASE_DIR, "produccion.db")

app = Flask(__name__, template_folder=TEMPLATE_DIR)
app.secret_key = "total_clean_2026"

# Diccionario global de alertas
alerta_actual = {
    "activa": False,
    "tipo": None,
    "hospital": None,
    "mensaje": None
}

def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS registros (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT,
            hospital TEXT,
            tipo_prenda TEXT,
            cantidad INTEGER,
            estimado INTEGER,
            maquina TEXT,
            turno TEXT
        )
        ''')
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS paradas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT,
            maquina TEXT,
            motivo TEXT,
            duracion INTEGER,
            turno TEXT
        )
        ''')
        conn.commit()

init_db()

@app.route("/")
def index():
    lang = request.args.get("lang")
    if lang in ["es", "pt"]:
        session["lang"] = lang
    elif "lang" not in session:
        user_lang = request.headers.get("Accept-Language", "")
        session["lang"] = "pt" if "pt" in user_lang.lower() else "es"

    fecha_busqueda = request.args.get("fecha_busqueda")
    if not fecha_busqueda:
        fecha_busqueda = datetime.now().strftime("%Y-%m-%d")

    try:
        dt = datetime.strptime(fecha_busqueda, "%Y-%m-%d")
        fecha_pantalla = dt.strftime("%d/%m/%Y")
    except ValueError:
        fecha_pantalla = fecha_busqueda

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
        SELECT hospital, tipo_prenda, SUM(cantidad) AS total_cant, SUM(estimado) AS total_est
        FROM registros
        WHERE fecha LIKE ?
        GROUP BY hospital, tipo_prenda
        ORDER BY hospital ASC
        """, (fecha_busqueda + "%",))
        raw_resumen = cursor.fetchall()

        resumen = []
        for r in raw_resumen:
            cant = r["total_cant"] if r["total_cant"] is not None else 0
            est = r["total_est"] if r["total_est"] is not None else 1
            resumen.append({
                "hospital": r["hospital"],
                "tipo_prenda": r["tipo_prenda"],
                "cantidad": cant,
                "estimado": est,
                "pct": round((cant / est) * 100, 1) if est > 0 else 0.0
            })

        cursor.execute("""
        SELECT id, fecha, hospital, tipo_prenda, cantidad, estimado, maquina, turno
        FROM registros
        WHERE fecha LIKE ?
        ORDER BY id DESC LIMIT 10
        """, (fecha_busqueda + "%",))
        historial = [dict(row) for row in cursor.fetchall()]

        cursor.execute("""
        SELECT id, fecha, maquina, motivo, duracion, turno
        FROM paradas
        WHERE fecha LIKE ?
        ORDER BY id DESC
        """, (fecha_busqueda + "%",))
        historial_paradas = [dict(row) for row in cursor.fetchall()]

    return render_template(
        "index.html",
        fecha_actual=fecha_pantalla,
        fecha_input=fecha_busqueda,
        resumen=resumen,
        todos_registros=historial,
        paradas_registradas=historial_paradas,
        lang=session.get("lang", "es"),
        alerta_actual=alerta_actual
    )

@app.route("/registrar", methods=["POST"])
def registrar():
    hospital = request.form.get("hospital")
    tipo_prenda = request.form.get("tipo_prenda")
    maquina = request.form.get("maquina")
    turno = request.form.get("turno")
    try:
        cantidad = int(request.form.get("cantidad", 0))
        estimado = int(request.form.get("estimado", 0))
    except (ValueError, TypeError):
        cantidad, estimado = 0, 0

    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if hospital and tipo_prenda and cantidad > 0 and estimado > 0:
        with sqlite3.connect(DB_FILE) as conn:
            conn.cursor().execute("""
            INSERT INTO registros (fecha, hospital, tipo_prenda, cantidad, estimado, maquina, turno)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (ahora, hospital, tipo_prenda, cantidad, estimado, maquina, turno))
            conn.commit()
    return redirect(url_for("index"))

@app.route("/paradas")
def paradas():
    return render_template("paradas.html", lang=session.get("lang", "es"))

@app.route("/registrar_parada", methods=["POST"])
def registrar_parada():
    maquina = request.form.get("maquina_parada")
    motivo = request.form.get("motivo")
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if maquina and motivo:
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO paradas (fecha, maquina, motivo, duracion, turno)
            VALUES (?, ?, ?, 0, 'N/A')
            """, (ahora, maquina, motivo))
            conn.commit()
    return redirect(url_for("index"))

@app.route("/editar/<int:registro_id>", methods=["GET"])
def editar(registro_id):
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM registros WHERE id = ?", (registro_id,))
        registro = cursor.fetchone()
        if registro:
            return render_template("editar.html", reg=dict(registro), lang=session.get("lang", "es"))
    return redirect(url_for("index"))

@app.route("/actualizar/<int:registro_id>", methods=["POST"])
def actualizar(registro_id):
    hospital = request.form.get("hospital")
    tipo_prenda = request.form.get("tipo_prenda")
    maquina = request.form.get("maquina")
    turno = request.form.get("turno")
    try:
        cantidad = int(request.form.get("cantidad", 0))
        estimado = int(request.form.get("estimado", 0))
    except (ValueError, TypeError):
        cantidad, estimado = 0, 0

    if hospital and tipo_prenda and cantidad > 0 and estimado > 0:
        with sqlite3.connect(DB_FILE) as conn:
            conn.cursor().execute("""
            UPDATE registros
            SET hospital=?, tipo_prenda=?, cantidad=?, estimado=?, maquina=?, turno=?
            WHERE id=?
            """, (hospital, tipo_prenda, cantidad, estimado, maquina, turno, registro_id))
            conn.commit()
    return redirect(url_for("index"))

@app.route("/eliminar/<int:registro_id>", methods=["POST"])
def eliminar(registro_id):
    with sqlite3.connect(DB_FILE) as conn:
        conn.cursor().execute("DELETE FROM registros WHERE id = ?", (registro_id,))
        conn.commit()
    return redirect(url_for("index"))

@app.route("/eliminar_parada/<int:parada_id>", methods=["POST"])
def eliminar_parada(parada_id):
    with sqlite3.connect(DB_FILE) as conn:
        conn.cursor().execute("DELETE FROM paradas WHERE id = ?", (parada_id,))
        conn.commit()
    return redirect(url_for("index"))

@app.route("/limpiar_emergencia_hospital", methods=["POST"])
def limpiar_emergencia_hospital():
    global alerta_actual
    alerta_actual["activa"] = False
    alerta_actual["tipo"] = None
    alerta_actual["hospital"] = None
    alerta_actual["mensaje"] = None
    return redirect(url_for("index"))

@app.route("/exportar_nota_excel")
def exportar_nota_excel():
    numero_nota_raw = request.args.get("numero_nota", "0")
    cliente = request.args.get("cliente", "General")

    try:
        numero_nota = int(numero_nota_raw)
    except (ValueError, TypeError):
        numero_nota = 0

    output = io.BytesIO()
    wrapper = io.TextIOWrapper(output, encoding='utf-8-sig', newline='')
    writer = csv.writer(wrapper)

    writer.writerow(["TOTALClean - HIGIENIZACAO TEXTIL"])
    writer.writerow([f"NOTA DE ENTREGA Nro: {numero_nota}"])
    writer.writerow([f"CLIENTE: {cliente.upper()}"])
    writer.writerow([f"DATA DE EMISSAO: {datetime.now().strftime('%d/%m/%Y')}"])
    writer.writerow([])

    writer.writerow(["ID REGISTRO", "DATA/HORA", "CLIENTE", "PRODUTO / PECA", "QUANTIDADE", "MAQUINA", "TURNO"])

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, fecha, hospital, tipo_prenda, cantidad, maquina, turno
            FROM registros
            WHERE id = ?
        """, (numero_nota,))

        for row in cursor.fetchall():
            writer.writerow([row["id"], row["fecha"], row["hospital"], row["tipo_prenda"], row["cantidad"], row["maquina"], row["turno"]])

    wrapper.flush()
    csv_content = output.getvalue()

    response = make_response(csv_content)
    response.headers["Content-Disposition"] = f"attachment; filename=Nota_{numero_nota}_{cliente.replace(' ', '_')}.csv"
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    return response

@app.route("/descargar_reporte")
def descargar_reporte():
    output = io.BytesIO()
    wrapper = io.TextIOWrapper(output, encoding='utf-8-sig', newline='')
    writer = csv.writer(wrapper)

    writer.writerow(["OptiWash - REPORTES DE PRODUCCION"])
    writer.writerow([f"Fecha de Exportacion: {datetime.now().strftime('%d/%m/%Y')}", f"Hora: {datetime.now().strftime('%H:%M:%S')}"])
    writer.writerow([])

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("SELECT SUM(cantidad) AS g_cant, SUM(estimado) AS g_est FROM registros")
        global_data = cursor.fetchone()

        g_cant = 0
        g_est = 0
        if global_data:
            g_cant = global_data["g_cant"] if global_data["g_cant"] is not None else 0
