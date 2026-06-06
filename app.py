from flask import Flask, jsonify

# Inicializa la aplicación
app = Flask(__name__)

# Define la ruta principal (Home)
@app.route('/')
def home():
    return "¡Hola! Tu servidor en Flask está funcionando correctamente."

# Define una ruta secundaria que devuelve datos en formato JSON
@app.route('/api/datos')
def obtener_datos():
    info = {
        "estado": "activo",
        "framework": "Flask",
        "lenguaje": "Python"
    }
    return jsonify(info)

# Ejecuta el servidor en modo desarrollo
if __name__ == '__main__':
    app.run(debug=True)
