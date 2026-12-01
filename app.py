# Servidor Flask
import csv
import io
from functools import wraps
from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for

import datos
import logica

app = Flask(__name__)

app.secret_key = "clave-secreta-simulacion-puma"

def _respuesta_error(codigo, titulo, mensaje):
    if request.path.startswith("/api"):
        return jsonify({"ok": False, "mensajes": [mensaje]}), codigo
    return render_template("error.html", codigo=codigo, titulo=titulo, mensaje=mensaje), codigo

@app.before_request
def revisar_session():
    if request.endpoint is None or request.endpoint == "static":
        return
    if "usuario" in session:
        persona = datos.obtener_usuario(session["usuario"])
        if persona is None or not persona["activo"]:
            session.clear()
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "mensajes": ["Tu sesión ya no es valida. Inicia sesión de nuevo."]}), 401    
            return redirect(url_for("login"))
        session["rol"] = persona["rol"]
        session["nombre"] = persona["nombre"]

# Control de acceso
def rol_requerido(*roles_permetidos):
    def decorador(funcion):
        @wraps(funcion)
        def envoltura(*args, **kwargs):
            es_api = request.path.startswith("/api/")

            # Hay sesion iniciada
            if "usuario" not in session:
                if es_api:
                    return jsonify({"ok": False, "mensajes": ["Debes iniciar sesión."]}), 401
                return redirect(url_for("login"))

            # El rol tiene permiso
            rol = session["rol"]
            if rol != "Administrador" and rol not in roles_permetidos:
                return _respuesta_error(403, "Acceso no permitido", "Acceso no permitido para tu rol")
                return mensaje, 403

            # Todo bien: Se ejecuta la ruta original
            return funcion(*args, **kwargs)
        return envoltura
    return decorador

# Rurtas de paginas
@app.route("/")
def index():
    if "usuario" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login")
def login():
    if "usuario" in session:
        return redirect(url_for("dashboard"))
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@rol_requerido(*datos.ROLES)
def dashboard():
    return render_template("dashboard.html")

# Rutas de API
@app.route("/api/login", methods=["POST"])
def api_login():
    # Datos que envia el navegador con fetch
    datos_recibidos = request.get_json(silent=True) or {}
    usuario = datos_recibidos.get("usuario", "")
    password = datos_recibidos.get("password", "")

    persona = logica.verificar_credenciales(usuario, password)

    if persona is None:
        return jsonify({"ok": False, "mensajes": ["Usuario o contraseña incorrectos."]}), 401

    # Guardamos la sesion 
    session["usuario"] = persona["usuario"]
    session["nombre"] = persona["nombre"]
    session["rol"] = persona["rol"]

    return jsonify({"ok": True, "nombre": persona["nombre"],
                    "rol": persona["rol"],
                    "redirigir": url_for("dashboard"),
                    }), 200

# Rutas de pagina: registro y validación
@app.route("/registrar")
@rol_requerido("Ejecutivo de trafico")
def registrar():
    return render_template("registrar.html")

@app.route("/validacion")
@rol_requerido("Ejecutivo de trafico")
def validacion():
    return render_template("validacion.html")

# Rutas de API: Catalogo y embarques
@app.route("/api/catalogo")
@rol_requerido("Ejecutivo de trafico")
def api_catalogo():
    return jsonify({"ok": True, "catalogo": datos.CATALOGO}), 200

@app.route("/api/embarques", methods=["GET"])
@rol_requerido(*datos.ROLES)
def api_embarques():
    estatus = request.args.get("estatus", "").strip()
    buscar = request.args.get("buscar", "").strip().upper()

    resultado = []
    for e in datos.listar_embarques():
        if estatus and e["estatus"] != estatus:
            continue
        if buscar and buscar not in e["contenedor"].upper():
            continue
        item = dict(e)
        item["siguiente"] = logica.siguiente_estatus(e["estatus"])
        item["puede_cambiar"] = bool(item["siguiente"]) and item["siguiente"] != datos.ESTATUS[4] and logica.rol_puede_asignar(session["rol"], item["siguiente"])
        item["puede_recibir"] = session["rol"] in ("Personal de CD", "Administrador") and e["estatus"] == datos.ESTATUS[3]
        item["recepcionado"] = e["estatus"] == datos.ESTATUS[4]
        item["puede_rastrear"] = session["rol"] in ("Ejecutivo de trafico", "Agente aduanal", "Administrador")
        item["puede_editar"] = session["rol"] in ("Ejecutivo de trafico", "Administrador") and e["estatus"] in datos.ESTATUS[:3]
        item["puede_eliminar"] = session["rol"] == "Administrador" and e["estatus"] == datos.ESTATUS[0]
        resultado.append(item)

    return jsonify({"ok": True, "embarques": resultado}), 200

@app.route("/api/embarques", methods = ["POST"])
@rol_requerido("Ejecutivo de trafico")
def api_registrar_embarque():
    recibido = request.get_json(silent=True) or {}
    embarque, errores = logica.registrar_embarque(recibido, session["usuario"])

    if errores:
        # Si el problema es un contenedor repetido (409)
        codigo = 409 if "El contenedor ya existe." in errores else 400
        return jsonify({"ok": False, "mensajes": errores}), codigo

    return jsonify({
        "ok": True,
        "id": embarque["id"],
        "mensajes": ["Embarque " + embarque["id"] + " registrado correctamente."],
    }), 201

@app.route("/api/embarques/<id_embarque>/validacion")
@rol_requerido("Ejecutivo de trafico")
def api_validacion(id_embarque):
    resultado = logica.validar_embarque(id_embarque)

    if resultado is None:
        return jsonify({"ok": False, "mensajes": ["El embarque no existe."]}), 404
    
    return jsonify({"ok": True, "validacion": resultado}), 200

# Costeo
@app.route("/costeo")
@rol_requerido("Agente aduanal", "Gerencia / Finanzas")
def costeo():
    return render_template("costeo.html")

@app.route("/api/embarques/<id_embarque>/costeo")
@rol_requerido("Agente aduanal", "Gerencia / Finanzas")
def api_costeo(id_embarque):
    resultado = logica.calcular_costeo(id_embarque)

    if resultado is None:
        return jsonify({"ok": False, "mensajes": ["El embarque no existe."]}), 404

    return jsonify({"ok": True, "costeo": resultado}), 200

@app.route("/api/dashboard")
@rol_requerido(*datos.ROLES)
def api_dashboard():
    return jsonify({"ok": True, "resumen": logica.resumen_dashboard()}), 200

@app.route("/embarques")
@rol_requerido(*datos.ROLES)
def embarques():
    return render_template("embarques.html", estatus = datos.ESTATUS)

@app.route("/api/embarques/<id_embarque>/estatus", methods = ["POST"])
@rol_requerido("Ejecutivo de trafico", "Agente aduanal")
def api_cambiar_estatus(id_embarque):
    recibido = request.get_json(silent=True) or {}
    resultado, errores, codigo = logica.cambiar_estatus(
        id_embarque, recibido.get("estatus"), recibido.get("fecha"),
        recibido.get("comentario"), session["rol"], session["usuario"]
    )

    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo

    return jsonify({"ok": True, "mensajes": ["Estatus actualizado a " + resultado["estatus"] + "."]}), 200

@app.route("/api/embarques/<id_embarque>/historial")
@rol_requerido(*datos.ROLES)
def api_historial(id_embarque):
    if logica.buscar_embarque(id_embarque) is None:
        return jsonify({"ok": False, "mensajes": ["El embarque no existe."]}), 404

    return jsonify({"ok": True, "historial": datos.listar_historial(id_embarque)}), 200

# Rastreo
@app.route("/rastreo")
@rol_requerido("Ejecutivo de trafico", "Agente aduanal")
def rastreo():
    return render_template("rastreo.html", catalogo = datos.CATALOGO)

@app.route("/api/rastreo")
@rol_requerido("Ejecutivo de trafico", "Agente aduanal")
def api_buscar_rastreo():
    resultado, errores = logica.buscar_rastreo(request.args.get("contenedor"), request.args.get("sku"))
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), 400
    return jsonify({"ok": True, "resultados": resultado}), 200

@app.route("/api/rastreo/<contenedor>")
@rol_requerido("Ejecutivo de trafico", "Agente aduanal")
def api_fecha_rastreo(contenedor):
    ficha = logica.ficha_rastreo(contenedor)
    if ficha is None:
        return jsonify({"ok": False, "mensajes": ["El contenedor no existe."]}),404
    return jsonify({"ok": True, "ficha": ficha}), 200

# Edicion y Eliminacion de Embarques
@app.route("/editar/<id_embarque>")
@rol_requerido("Ejecutivo de trafico")
def editar(id_embarque):
    return render_template("editar.html", id_embarque=id_embarque, puertos=datos.PUERTOS)

@app.route("/api/embarques/<id_embarque>", methods=["GET"])
@rol_requerido("Ejecutivo de trafico")
def api_obtener_embarque(id_embarque):
    embarque = logica.buscar_embarque(id_embarque)
    if embarque is None:
        return jsonify({"ok": False, "mensajes": ["El embarque no existe"]}), 404
    if embarque["estatus"] not in datos.ESTATUS[:3]:
        return jsonify({"ok": False, "mensajes": ["Ya no se puede editar: el embarque esta en " + embarque["estatus"] + "."]}), 400
    return jsonify({"ok": True, "embarque": embarque}), 200

@app.route("/api/embarques/<id_embarque>", methods=["PUT"])
@rol_requerido("Ejecutivo de trafico")
def api_editar_embarque(id_embarque):
    recibido = request.get_json(silent=True) or {}
    resultado, errores, codigo = logica.editar_embarque(id_embarque, recibido)
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo
    return jsonify({"ok": True, "mensajes": ["Embarque " + id_embarque + " actualizado correctamente."]}), 200

@app.route("/api/embarques/<id_embarque>", methods=["DELETE"])
@rol_requerido()
def api_eliminar_embarque(id_embarque):
    errores, codigo = logica.eliminar_embarque(id_embarque)
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo
    return jsonify({"ok": True, "mensajes": ["Embarque " + id_embarque + " eliminado"]}), 200

# Recepcion en el centro de distribucion
@app.route("/recepcion")
@rol_requerido(*datos.ROLES)
def recepcion():
    return render_template("recepcion.html")

@app.route("/api/recepcion/<id_embarque>", methods=["GET"])
@rol_requerido(*datos.ROLES)
def api_ver_recepcion(id_embarque):
    r = logica.obtener_recepcion_completa(id_embarque)
    if r is None:
        return jsonify({"ok": False, "mensajes": ["El embarque no existe."]}), 404
    puede = session["rol"] in ("Personal de CD", "Administrador") and not r["registrada"] and r["estatus"] == datos.ESTATUS[3]
    return jsonify({"ok": True, "recepcion": r, "puede_registrar": puede}), 200

@app.route("/api/recepcion/<id_embarque>", methods=["POST"])
@rol_requerido("Personal de CD")
def api_registrar_recepcion(id_embarque):
    recibido = request.get_json(silent=True) or {}
    resultado, errores, codigo = logica.registrar_recepcion(id_embarque, recibido, session["usuario"])
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo
    return jsonify({"ok": True, "mensajes": ["Recepción de " + id_embarque + " registrada. El embarque quedo en Entregado en CD."]}), 200

# Gestion de usuarios
@app.route("/api/usuarios", methods=["GET"])
@rol_requerido()
def api_listar_usuarios():
    return jsonify({"ok": True, "usuarios": datos.listar_usuarios(), "roles": datos.ROLES, "actual": session["usuario"]}), 200

@app.route("/api/usuarios", methods=["POST"])
@rol_requerido()
def api_crear_usuario():
    resultado, errores, codigo = logica.crear_usuario_nuevo(request.get_json(silent=True) or {})
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo

    return jsonify({"ok": True, "mensajes": ["Usuario " + resultado["usuario"] + " creado correctamente."]}), 201

@app.route("/api/usuarios/<usuario>", methods=["PUT"])
@rol_requerido()
def api_editar_usuario(usuario):
    resultado, errores, codigo = logica.editar_usuario(usuario, request.get_json(silent=True) or {}, session["usuario"])
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo

    return jsonify({"ok": True, "mensajes": ["Usuario " + resultado["usuario"] + " actualizado."]}), 200

@app.route("/api/usuarios/<usuario>/password", methods=["POST"])
@rol_requerido()
def api_password_usuario(usuario):
    resultado, errores, codigo = logica.cambiar_password(usuario, request.get_json(silent=True) or {})
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo

    return jsonify({"ok": True, "mensajes": ["Contraseña de " + usuario + " actualizada."]}), 200

@app.route("/api/usuarios/<usuario>/estado", methods=["POST"])
@rol_requerido()
def api_estado_usuario(usuario):
    recibido = request.get_json(silent=True) or {}
    resultado, errores, codigo = logica.cambiar_estado(usuario, recibido.get("activo"), session["usuario"])
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo

    texto = "activo" if resultado["activo"] else "desactivo"
    return jsonify({"ok": True, "mensajes": ["Usuario " + resultado["usuario"] + " " + texto + "."]}), 200

@app.route("/usuarios")
@rol_requerido()
def usuarios():
    return render_template("usuarios.html")

# Expedinete
@app.route("/api/expediente/<id_embarque>", methods=["GET"])
@rol_requerido(*datos.ROLES)
def api_expediente(id_embarque):
    expediente = logica.armar_expediente(id_embarque, session["rol"])
    if expediente is None:
        return jsonify({"ok": False, "mensajes": ["El embarque no existe."]}), 404
    return jsonify({"ok": True, "expediente": expediente}), 200

@app.route("/api/expediente/<id_embarque>/documentos", methods=["PUT"])
@rol_requerido("Ejecutivo de trafico", "Agente aduanal")
def api_guardar_documento(id_embarque):
    recibido = request.get_json(silent=True) or {}
    resultado, errores, codigo = logica.registrar_documento(id_embarque, recibido, session["rol"], session["usuario"])
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo
    return jsonify({"ok": True, "mensajes": [resultado["tipo"] + "registrado correctamente."]}), 200

@app.route("/api/expediente/<id_embarque>/documentos/<tipo>", methods=["DELETE"])
@rol_requerido("Ejecutivo de trafico", "Agente aduanal")
def api_eliminar_documento(id_embarque, tipo):
    errores, codigo = logica.eliminar_documento(id_embarque, tipo, session["rol"])
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo
    return jsonify({"ok": True, "mensajes": [tipo + " eliminado del expediente."]}), 200

@app.route("/expediente/<id_embarque>")
@rol_requerido(*datos.ROLES)
def pagina_expediente(id_embarque):
    return render_template("expediente.html", id_embarque=id_embarque)

# ReEPORTES

def _celda_csv(valor):
    if isinstance(valor, str) and valor[:1] in ("=", "+", "-", "@"):
        return "'" + valor
    return valor

@app.route("/reportes")
@rol_requerido("Agente aduanal", "Gerencia / Finanzas")
def reportes():
    return render_template("reportes.html", estatus=datos.ESTATUS)

@app.route("/api/reportes/<nombre>")
@rol_requerido("Agente aduanal", "Gerencia / Finanzas")
def api_reportes(nombre):
    reporte, errores, codigo = logica.generar_reporte(nombre, request.args.get("estatus"))
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo
    return jsonify({"ok": True, "reporte": reporte}), 200

@app.route("/api/reportes/<nombre>/csv")
@rol_requerido("Agente aduanal", "Gerencia / Finanzas")
def api_reporte_csv(nombre):
    reporte, errores, codigo = logica.generar_reporte(nombre, request.args.get("estatus"))
    if errores:
        return jsonify({"ok": False, "mensajes": errores}), codigo

    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(reporte["columnas"])
    for fila in reporte["filas"]:
        escritor.writerow([_celda_csv(v) for v in fila])
    escritor.writerow([])
    escritor.writerow([_celda_csv(reporte["resumen"])])
    archivo = "reporte_" + nombre + "_" + datos.fecha_referencia() + ".csv"
    return Response("\ufeff" + salida.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=" + archivo})

# Paginas de Error
@app.errorhandler(404)
def error_404(error):
    return _respuesta_error(404, "Pagina no encontrada", "La direccion que buscas no existe.")

@app.errorhandler(405)
def error_405(error):
    return _respuesta_error(405, "Metodo no permitido", "Esa direccion no acepta esta operación.")

@app.errorhandler(500)
def error_500(error):
    return _respuesta_error(500, "Error del servidor", "Ocurrio un problema al procesar tu solicitud. Intente de nuevo.")
if __name__ == "__main__":
    app.run(debug=True)