# Reglas y calculos

from datetime import datetime
from werkzeug.security import check_password_hash, generate_password_hash

import traceback
import datos
import re

# Verificar usuario y contraseña
def verificar_credenciales(usuario, password):
    usuario = (usuario or "").strip().lower()
    password = password or ""

    if usuario == "":
        return None

    persona = datos.obtener_usuario(usuario)
    if persona is None:
        return None

    if check_password_hash(persona["password_hash"], password):
        if not persona["activo"]:
            return None
        return persona

    return None

def buscar_embarque(id_embarque):
    return datos.obtener_embarque(id_embarque)

def validar_embarque(id_embarque):
    embarque = buscar_embarque(id_embarque)
    if embarque is None:
        return None

    filas = []
    discrepancias = 0

    for item in embarque["skus"]:
        pedido = item["pedido"]
        factura = item["factura"]
        diferencia = factura - pedido

        if diferencia == 0:
            estado = "Coincide"
        elif diferencia < 0:
            estado = "Faltante"
        else:
            estado = "Excedente"

        if estado != "Coincide":
            discrepancias += 1

        filas.append({
            "sku": item["sku"],
            "pedido": pedido,
            "factura": factura,
            "diferencia": diferencia,
            "estado": estado,
        })

    return { "id": embarque["id"], "contenedor": embarque["contenedor"], "filas": filas,
            "discrepancias": discrepancias, "validado": discrepancias == 0,}

def _fecha_valida(texto):
    try:
        datetime.strptime(texto, "%Y-%m-%d")
        return True
    except (ValueError, TypeError):
        return False

def _numero_no_negativo(valor):
    try:
        numero = float(valor)
    except (ValueError, TypeError):
        return None
    return numero if numero >= 0 else None

def validar_datos_embarque(nuevo, id_actual=None):
    errores = []

    # Campos de texto obligatorios
    campos = [("contenedor", "El contenedor"), ("origen", "El origen"),
              ("puerto_destino", "El puerto de destino"), ("naviera", "La naviera")]

    for clave, nombre in campos:
        if not str(nuevo.get(clave, "")).strip():
            errores.append(nombre + " es obligatorio.")

    # Contenedor repetido (sin distinguir mayusculas)
    contenedor = str(nuevo.get("contenedor", "")).strip().upper()
    if contenedor:
        existente = datos.obtener_id_contenedor(contenedor)
        if existente is not None and existente != id_actual:
            errores.append("El contenedor ya existe.")

    # Puerto valido
    if nuevo.get("puerto_destino") and nuevo["puerto_destino"] not in datos.PUERTOS:
        errores.append("El puerto de destino no es valido.")

    # Fechas
    salida = nuevo.get("fecha_salida")
    eta = nuevo.get("eta")
    if not _fecha_valida(salida):
        errores.append("La fecha de salida no es valida.")
    if not _fecha_valida(eta):
        errores.append("La fecha de ETA no es valida.")
    if _fecha_valida(salida) and _fecha_valida(eta) and eta <= salida:
        errores.append("El ETA debe ser posterior a la fecha de salida.")

    # flete y honorarios
    if _numero_no_negativo(nuevo.get("flete")) is None:
        errores.append("El flete debe de ser un numero mayor o igaul a 0.")
    if _numero_no_negativo(nuevo.get("honorarios")) is None:
        errores.append("Los honorarios deben de ser un numero mayor o igual a 0.")

    # SKUs
    skus = nuevo.get("skus")
    if not isinstance(skus, list) or len(skus) == 0:
        errores.append("Debes agregar al menos un SKU.")
    else:
        catalogo = [p["sku"] for p in datos.CATALOGO]
        vistos = []
        for item in skus:
            sku = item.get("sku")
            if sku not in catalogo:
                errores.append("El SKU " + str(sku) + " no existe en el catalogo.")
            elif sku in vistos:
                errores.append("El sku " + sku + " esta repetido.")
            vistos.append(sku)

            for campo in ("pedido", "factura"):
                valor = item.get(campo)
                if not isinstance(valor, int) or isinstance(valor, bool) or valor < 0:
                    errores.append("Cantidad de " + campo + " invalida en " + str(sku) + ".")

    return errores

def registrar_embarque(nuevo, usuario=None):
    errores = validar_datos_embarque(nuevo)
    if errores:
        return None, errores

    embarque = {
        "contenedor": nuevo["contenedor"].strip().upper(),
        "origen": nuevo["origen"].strip(),
        "puerto_destino": nuevo["puerto_destino"],
        "naviera": nuevo["naviera"].strip(),
        "fecha_salida": nuevo["fecha_salida"],
        "eta": nuevo["eta"],
        "fecha_arribo": None,
        "estatus": datos.ESTATUS[0],
        "flete": float(nuevo["flete"]),
        "honorarios": float(nuevo["honorarios"]),
        "skus": [{"sku": i["sku"], "pedido": i["pedido"], "factura": i["factura"]}
                 for i in nuevo["skus"]],
    }
    try:
        id_usuario = datos.obtener_id_usuario(usuario) if usuario else None
        embarque["id"] = datos.guardar_embarque(embarque, id_usuario)
    except Exception:
        return None, ["No se pudo guardar el embarque en la base de datos."]
    return embarque, []
    
# Costeo
def _producto(sku):
    for p in datos.CATALOGO:
        if p["sku"] == sku:
            return p
    return None

def calcular_costeo(id_embarque):
    embarque = buscar_embarque(id_embarque)
    if embarque is None:
        return None

    items = []
    for item in embarque["skus"]:
        if item["factura"] > 0:
            producto = _producto(item["sku"])
            valor_origen = producto["precio_origen"] * item["factura"]
            items.append((item, producto, valor_origen))

    total_origen = sum(i[2] for i in items)
    filas = []
    total_aterrizado = 0.0

    for item, producto, valor_origen in items:
        proporcion = valor_origen / total_origen if total_origen > 0 else 0
        flete = embarque["flete"] * proporcion
        honorarios = embarque["honorarios"] * proporcion
        valor_aduana = valor_origen + flete

        fraccion = datos.FRACCIONES[producto["fraccion_clave"]]
        igi = valor_aduana * fraccion["igi"]
        dta = valor_aduana * datos.DTA
        iva = (valor_aduana + igi + dta) * datos.IVA

        aterrizado = valor_origen + flete + honorarios + igi + dta
        por_pieza = aterrizado / item["factura"]
        total_aterrizado += aterrizado

        filas.append({
            "sku": item["sku"],
            "cantidad": item["factura"],
            "fraccion": fraccion["fraccion"],
            "tasa_igi": fraccion["igi"],
            "valor_origen": round(valor_origen, 2),
            "flete": round(flete, 2),
            "honorarios": round(honorarios, 2),
            "igi": round(igi, 2),
            "dta": round(dta, 2),
            "iva": round(iva, 2),
            "aterrizado": round(aterrizado, 2),
            "por_pieza_usd": round(por_pieza, 2),
            "por_pieza_mxn": round(por_pieza * datos.TIPO_CAMBIO, 2),
        })

    validacion = validar_embarque(id_embarque)
    return{
        "id": embarque["id"],
        "contenedor": embarque["contenedor"],
        "filas": filas,
        "total_usd": round(total_aterrizado, 2),
        "total_mxn": round(total_aterrizado * datos.TIPO_CAMBIO, 2),
        "tipo_cambio": datos.TIPO_CAMBIO,
        "discrepancias": validacion["discrepancias"],
    }

# Alertas y dashboard
def _dias_entre(fecha_inicio, fecha_fin):
    inicio = datetime.strptime(fecha_inicio, "%Y-%m-%d")
    fin = datetime.strptime(fecha_fin, "%Y-%m-%d")
    return (fin - inicio).days

def calcular_alertas(embarque):
    alertas = []
    hoy = datos.fecha_referencia()

    en_transito = datos.ESTATUS[1]
    en_puerto = datos.ESTATUS[2]

    if embarque["estatus"] == en_puerto and embarque["fecha_arribo"]:
        dias = _dias_entre(embarque["fecha_arribo"], hoy)
        dias_demora = max(0, dias - datos.DIAS_LIBRES_PUERTO)
        if dias_demora > 0:
            costo = dias_demora * datos.COSTO_DEMORA_DIA
            alertas.append({
                "tipo": "Demora en puerto",
                "gravedad": "Alta",
                "detalle": str(dias) + " días en puerto, " + str(dias_demora) +
                           " con cobro (USD " + str(costo) + ")",
            })
        elif dias >= 3:
            alertas.append({
                "tipo": "Riesgo de demora",
                "gravedad": "Media",
                "detalle": str(dias) + " días en puerto, cerca del límite de " +
                           str(datos.DIAS_LIBRES_PUERTO),
            })

    if embarque["estatus"] == en_transito and embarque["eta"] < hoy:
        retraso = _dias_entre(embarque["eta"], hoy)
        alertas.append({
            "tipo": "Retraso en tránsito",
            "gravedad": "Media",
            "detalle": "El ETA ya pasó hace " + str(retraso) + " día(s)",
        })

    validacion = validar_embarque(embarque["id"])
    if validacion["discrepancias"] > 0:
        alertas.append({
            "tipo": "Discrepancia en documentos",
            "gravedad": "Media",
            "detalle": str(validacion["discrepancias"]) + " SKU(s) no coinciden con la factura",
        })
    if embarque["estatus"] == datos.ESTATUS[4]:
        rec = obtener_recepcion_completa(embarque["id"])
        if rec and rec["registrada"] and rec["discrepancias"] > 0:
            alertas.append({
                "tipo": "Discrepancia en recepcion",
                "gravedad": "Media",
                "detalle": str(rec["discrepancias"]) + " SKU(s) con diferencia o daños en el CD"
            })
    if embarque["estatus"] in datos.ESTATUS[2:]:
        registrados = datos.listar_documentos(embarque["id"])
        faltan = len(datos.TIPOS_DOCUMENTO) - len(registrados)
        if faltan > 0:
            alertas.append({
                "tipo": "Expediente incompleto",
                "gravedad": "Baja",
                "detalle": "Faltan " + str(faltan) + " de " + str(len(datos.TIPOS_DOCUMENTO)) + " documentos", 
            })
    return alertas

def resumen_dashboard():
    embarques = datos.listar_embarques()
    listar_alertas = []
    con_alertas = 0

    for e in embarques:
        alertas = calcular_alertas(e)
        if alertas:
            con_alertas += 1
        for a in alertas:
            listar_alertas.append({
                "id": e["id"],
                "contenedor": e["contenedor"],
                "tipo": a["tipo"],
                "gravedad": a["gravedad"],
                "detalle": a["detalle"],
            })

    return {
        "total": len(embarques),
        "en_transito": sum(1 for e in embarques if e["estatus"] == datos.ESTATUS[1]),
        "en_puerto": sum(1 for e in embarques if e["estatus"] == datos.ESTATUS[2]),
        "con_alertas": con_alertas, "alertas": listar_alertas,
    }

PERMISOS_ESTATUS = {
    "Ejecutivo de trafico": ["En transito", "En puerto"],
    "Agente aduanal": ["Liberado"],
}

def siguiente_estatus(estatus):
    lista = datos.ESTATUS
    if estatus not in lista:
        return None

    posicion = lista.index(estatus)
    if posicion + 1 >= len(lista):
        return None
    return lista[posicion + 1]

def rol_puede_asignar(rol, estatus):
    if rol == "Administrador":
        return True
    return estatus in PERMISOS_ESTATUS.get(rol, [])

def cambiar_estatus(id_embarque, nuevo, fecha, comentario, rol, usuario):
    embarque = buscar_embarque(id_embarque)
    if embarque is None:
        return None, ["El embarque no existe."], 404

    nuevo = (nuevo or "").strip()
    comentario = (comentario or "").strip()

    siguiente = siguiente_estatus(embarque["estatus"])
    if siguiente is None:
        return None, ["El embarque ya esta en el ultimo estatus."], 400
    if nuevo != siguiente:
        return None, ["Solo se puede avanzar al siguiente estatus: " + siguiente + "."], 400
    if nuevo == datos.ESTATUS[4]:
        return None, ["La entrega al centro de destribucion se registra desde la pantalla de Recepcion."], 400
    if not rol_puede_asignar(rol, nuevo):
        return None, ["Tu rol no puede asignar el estatus " + nuevo + "."], 403

    errores = []
    if not _fecha_valida(fecha):
        errores.append("La fecha no es valida.")
    else:
        historial = datos.listar_historial(id_embarque)
        minima = historial[-1]["fecha"] if historial else embarque["fecha_salida"]
        if fecha < minima:
            errores.append("La fecha no puede ser anterior a " + minima + ".")
        if fecha > datos.fecha_referencia():
            errores.append("La fecha no puede ser futura.")
    if len(comentario) > 200:
        errores.append("El comentario no puede pasar de 200 caracteres.")
    if errores:
        return None, errores, 400

    try:
        id_usuario = datos.obtener_id_usuario(usuario)
        datos.cambiar_estatus(id_embarque, nuevo, fecha, id_usuario, comentario)
    except Exception:
        traceback.print_exc()
        return None, ["No se pudo guardar el cambio en la base de datos."], 500

    return {"id": id_embarque, "estatus": nuevo}, [], 200

# Rastreo
def _fecha_estatus(historial, estatus):
    fecha = None
    for h in historial:
        if h["estatus"] == estatus:
            fecha = h["fecha"]
    return fecha

def calcular_ficha_rastreo(embarque):
    hoy = datos.fecha_referencia()
    historial = datos.listar_historial(embarque["id"])
    lista = datos.ESTATUS
    posicion = lista.index(embarque["estatus"])

    # Dias en transito
    dias_transito = 0
    if posicion > 0:
        fin = embarque["fecha_arribo"] or hoy
        dias_transito = max(0, _dias_entre(embarque["fecha_salida"], fin))

    # Dias en puerto
    dias_puerto = 0
    if embarque["fecha_arribo"]:
        fin = hoy
        if posicion >= 3:
            fin = _fecha_estatus(historial, lista[3]) or hoy
        dias_puerto = max(0, _dias_entre(embarque["fecha_arribo"], fin))

    dias_demora = max(0, dias_puerto - datos.DIAS_LIBRES_PUERTO)
    costo_demora = dias_demora * datos.COSTO_DEMORA_DIA

    # ETA
    if posicion < 2:
        dias_eta = _dias_entre(hoy, embarque["eta"])
        if dias_eta >= 0:
            texto_eta = "Faltan " + str(dias_eta) + " dia(s) para el ETA."
        else:
            texto_eta = "Retraso de " + str(-dias_eta) + " dia(s) respecto al ETA."
    else:
        texto_eta = "El contenedor ya llego a puerto."

    # Linea de tiempo
    linea = []
    for i, nombre in enumerate(lista):
        registro = None
        for h in historial:
            if h["estatus"] == nombre:
                registro = h
        if i < posicion:
            estado = "completado"
        elif i == posicion:
            estado = "actual"
        else:
            estado = "pendiente"
            registro = None
        linea.append({
            "estatus": nombre,
            "estado": estado,
            "fecha": registro["fecha"] if registro else "",
            "usuario": registro["usuario"] if registro else "",
            "comentario": registro["comentario"] if registro else "",
        })

    # Producto del embarque 
    productos = []
    for item in embarque["skus"]:
        p = _producto(item["sku"])
        productos.append({
            "sku": item["sku"],
            "descripcion": p["descripcion"] if p else "",
            "cantidad": item["factura"],
        })

    return {
        "id": embarque["id"],
        "contenedor": embarque["contenedor"],
        "origen": embarque["origen"],
        "puerto_destino": embarque["puerto_destino"],
        "naviera": embarque["naviera"],
        "estatus": embarque["estatus"],
        "fecha_salida": embarque["fecha_salida"],
        "eta": embarque["eta"],
        "fecha_arribo": embarque["fecha_arribo"],
        "dias_transito": dias_transito,
        "dias_puerto": dias_puerto,
        "dias_demora": dias_demora,
        "costo_demora": costo_demora,
        "texto_eta": texto_eta,
        "alertas": calcular_alertas(embarque),
        "linea_tiempo": linea,
        "productos": productos,
    }

def buscar_rastreo(contenedor, sku):
    contenedor = (contenedor or "").strip().upper()
    sku = (sku or "").strip()
    if not contenedor and not sku:
        return None, ["Escribe un contenedor o elige un SKU."]

    cantidades = {}
    if sku:
        for r in datos.listar_embarques_sku(sku):
            cantidades[r["id"]] = r["factura"]

    resultado = []
    for e in datos.listar_embarques():
        if sku and e["id"] not in cantidades:
            continue
        if contenedor and contenedor not in e["contenedor"].upper():
            continue
        resultado.append({
            "id": e["id"],
            "contenedor": e["contenedor"],
            "puerto_destino": e["puerto_destino"],
            "estatus": e["estatus"],
            "eta": e["eta"],
            "cantidad": cantidades.get[e["id"]] if sku else sum(i["factura"] for i in e["skus"]),
        })
    return resultado, []

def ficha_rastreo(contenedor):
    id_embarque = datos.obtener_id_contenedor(contenedor)
    if id_embarque is None:
        return None
    return calcular_ficha_rastreo(buscar_embarque(id_embarque))

def editar_embarque(id_embarque, nuevo):
    embarque = buscar_embarque(id_embarque)
    if embarque is None:
        return None, ["El embarque no existe."], 404
    if embarque["estatus"] not in datos.ESTATUS[:3]:
        return None, ["Ya no se puede editar: el embarque esta en " + embarque["estatus"] + "."], 404
    nuevo = dict(nuevo or {})
    nuevo["contenedor"] = embarque["contenedor"]
    errores = validar_datos_embarque(nuevo, id_embarque)

    if not errores and embarque["fecha_arribo"] and nuevo["fecha_salida"] > embarque["fecha_arribo"]:
        errores.append("La fecha de salida no puede ser posterior a la de arribo (" + embarque["fecha_arribo"]+").")
    if errores:
        return None, errores, 400

    cambios = {
        "origen": nuevo["origen"].strip(),
        "puerto_destino": nuevo["puerto_destino"],
        "naviera": nuevo["naviera"].strip(),
        "fecha_salida": nuevo["fecha_salida"],
        "eta": nuevo["eta"],
        "flete": float(nuevo["flete"]),
        "honorarios": float(nuevo["honorarios"]),
        "skus": [{"sku": i["sku"], "pedido": i["pedido"], "factura": i["factura"]} for i in nuevo["skus"]],
    }
    try:
        datos.actualizar_embarque(id_embarque, cambios)
    except Exception:
        traceback.print_exc()
        return None, ["No se pudo guardar el cambio en la base de datos."], 500

    return {"id": id_embarque}, [], 200

def eliminar_embarque(id_embarque):
    embarque = buscar_embarque(id_embarque)
    if embarque is None:
        return["El embarque no existe"], 404
    if embarque["estatus"] != datos.ESTATUS[0]:
        return["Solo se puede eliminar embarques que siguen en " + datos.ESTATUS[0] + "."], 400
    try:
        datos.eliminar_embarque(id_embarque)
    except Exception:
        traceback.print_exc()
        return["No se pudo eliminar el embarque de la base de datos."], 500
    return [], 200

# Recepcion en el centro de distribucion
def _estado_recepcion(factura, recibida, danada):
    if recibida < factura:
        return "Faltante"
    if recibida > factura:
        return "Excedente"
    if danada > 0:
        return "Con daños"
    return "Coincide"

def _entero_valido(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) and valor >= 0

def obtener_recepcion_completa(id_embarque):
    embarque = buscar_embarque(id_embarque)
    if embarque is None:
        return None

    recepcion = datos.obtener_recepcion(id_embarque)
    filas = []
    discrepancias = 0

    for item in embarque["skus"]:
        producto = _producto(item["sku"])
        fila = {
            "sku": item["sku"],
            "descripcion": producto["descripcion"] if producto else "",
            "factura": item["factura"],
            "recibida": None,
            "danada": None,
            "diferencia": None,
            "estado": "",
        }
        if recepcion:
            dato = recepcion["filas"].get(item["sku"], {"recibida": 0, "danada": 0})
            fila["recibida"] = dato["recibida"]
            fila["danada"] = dato["danada"]
            fila["diferencia"] = dato["recibida"] - item["factura"]
            fila["estado"] = _estado_recepcion(item["factura"], dato["recibida"], dato["danada"])
            if fila["estado"] != "Coincide":
                discrepancias += 1
        filas.append(fila)

    return{
        "id": embarque["id"],
        "contenedor": embarque["contenedor"],
        "estatus": embarque["estatus"],
        "registrada": recepcion is not None,
        "fecha": recepcion["fecha"] if recepcion else "",
        "usuario": recepcion["usuario"] if recepcion else "",
        "observaciones": recepcion["observaciones"] if recepcion else "",
        "filas": filas,
        "discrepancias": discrepancias,
    }

def registrar_recepcion(id_embarque, recibido, usuario):
    embarque = buscar_embarque(id_embarque)
    if embarque is None:
        return None, ["El embarque no existe."], 404
    if embarque["estatus"] == datos.ESTATUS[4]:
        return None, ["La recepcion de este embarque ya fue registrada."], 400
    if embarque["estatus"] != datos.ESTATUS[3]:
        return None, ["Solo se puede registrar la recepcion de embarques Liberados."], 400

    recibido = recibido or {}
    fecha = recibido.get("fecha")
    observaciones = (recibido.get("observaciones") or "").strip()
    lista = recibido.get("skus")
    errores = []

    if not _fecha_valida(fecha):
        errores.append("La fecha no es valida.")
    else:
        historial = datos.listar_historial(id_embarque)
        minima = historial[-1]["fecha"] if historial else embarque["fecha_salida"]
        if fecha < minima:
            errores.append("La fecha no puede ser anterior a " + minima + ".")
        if fecha > datos.fecha_referencia():
            errores.append("La fecha no puede ser futura.")
    if len(observaciones) > 200:
        errores.append("Las observaciones no pueden pasar de 200 carecteres.")
    
    esperados = [i["sku"] for i in embarque["skus"]]
    filas = []
    if not isinstance(lista, list) or len(lista) == 0:
        errores.append("Faltan las cantidades recibidas.")
    else:
        vistos = []
        for item in lista:
            sku = item.get("sku") if isinstance(item, dict) else None
            recibida = item.get("recibida") if isinstance(item, dict) else None
            danada = item.get("danada") if isinstance(item, dict) else None

            if sku not in esperados:
                errores.append("El SKU " + str(sku) + " no pertenece a este embarque.")
                continue
            if sku in vistos:
                errores.append("El SKU " + sku + " esta repetido.")
                continue
            vistos.append(sku)

            if not _entero_valido(recibida) or not _entero_valido(danada):
                errores.append("Cantidades invalidas en " + sku + ".")
            elif danada > recibida:
                errores.append("En " + sku + " las piezas dañadas no pueden superar a las recibidas.")
            else:
                filas.append({"sku": sku, "recibida": recibida, "danada": danada})

        for sku in esperados:
            if sku not in vistos:
                errores.append("Falta capturar el SKU " + sku + ".")

    if errores:
        return None, errores, 400

    try:
        id_usuario = datos.obtener_id_usuario(usuario)
        datos.guardar_recepcion(id_embarque, fecha, id_usuario, observaciones, filas)
    except Exception:
        traceback.print_exc()
        return None, ["No se pudo guardar la recepcion en la base de datos."], 500

    return {"id": id_embarque}, [], 200

# Gestion de Usuarios
PATRON_USUARIO = re.compile(r"^[A-Za-z0-p_]{3,30}$")

def _texto(valor):
    return valor.strip() if isinstance(valor, str) else ""

def _errores_password(password):
    if not isinstance(password, str) or len(password) < 8:
        return["La contraseña debe tener al menos 8 caracteres."]
    if len(password) > 128:
        return["La contraseña no puede pasar de 128 caracteres."]
    return []

def _errores_nombre_rol(nombre, rol):
    errores = []
    if len(nombre) < 2 or len(nombre) > 80:
        errores.append("El nombre debe tener entre 2 y 80 caracteres.")
    if rol not in datos.ROLES:
        errores.append("El rol no es valido.")
    return errores

def crear_usuario_nuevo(recibido):
    recibido = recibido or {}
    nombre = _texto(recibido.get("nombre"))
    usuario = _texto(recibido.get("usuario")).lower()
    password = recibido.get("password")
    rol = recibido.get("rol")
    errores = _errores_nombre_rol(nombre, rol)
    if not PATRON_USUARIO.match(usuario):
        errores.append("El usuario debe tener de 3 a 30 caracteres: letras, numeros o guion bajo.")
    
    errores += _errores_password(password)
    if errores:
        return None, errores, 400
    if datos.obtener_usuario(usuario) is not None:
        return None, ["El usuario ya existe."], 409

    try:
        datos.crear_usuario(nombre, usuario, generate_password_hash(password), rol)
    except Exception:
        traceback.print_exc()
        return None, ["No se pudo guardar el usuario en la base de datos."], 500
    
    return {"usuario": usuario}, [], 201

def editar_usuario(objetivo, recibido, usuario_sesion):
    persona = datos.obtener_usuario(objetivo)
    if persona is None:
        return None, ["El usuario no existe"], 404

    recibido = recibido or {}
    nombre = _texto(recibido.get("nombre"))
    rol = recibido.get("rol")
    errores = _errores_nombre_rol(nombre, rol)
    if errores:
        return None, errores, 400

    quita_admin = persona["rol"] == "Administrador" and rol != "Administrador"
    if quita_admin:
        if persona["usuario"].lower() == (usuario_sesion or "").lower():
            return None, ["No puedes quitarte tu propio rol de Administrador."], 400
        if persona["activo"] and datos.contar_administradores_activos() <= 1:
            return None, ["Debe quedar al menos un administrador activo."], 400

    try:
        datos.actualizar_usuario(objetivo, nombre, rol)
    except Exception:
        traceback.print_exc()
        return None, ["No se pudo guardar el cambio en la base de datos."], 500

    return {"usuario": persona["usuario"]}, [], 200

def cambiar_password(objetivo, recibido):
    if datos.obtener_usuario(objetivo) is None:
        return None, ["El usuario no existe."], 404

    password = (recibido or {}).get("password")
    errores = _errores_password(password)
    if errores:
        return None, errores, 400

    try:
        datos.actualizar_password(objetivo, generate_password_hash(password))
    except Exception:
        traceback.print_exc()
        return None, ["No se pudo guardar la contraseña en la base de datos."], 500

    return {"usuario": objetivo}, [], 200

def cambiar_estado(objetivo, activo, usuario_session):
    persona = datos.obtener_usuario(objetivo)
    if persona is None:
        return None, ["El usuario no existe."], 404
    if not isinstance(activo, bool):
        return None, ["El estado no es valido."], 400
    if not activo:
        if persona["usuario"].lower() == (usuario_session or "").lower():
            return None, ["No puedes desactivar tu propio usuario."], 400
        if persona["rol"] == "Administrador" and persona["activo"] and datos.contar_administradores_activos() <= 1:
            return None, ["Debe quedar al menos un administrador activo."], 400

    try:
        datos.cambiar_estado_usuario(objetivo, activo)
    except Exception:
        traceback.print_exc()
        return None, ["No se pudo guardar el cambio en la base de datos."], 500

    return {"usuario": persona["usuario"], "activo": activo}, [], 200

# Expediente
ROLES_REGISTRAN_DOCUMENTOS = ("Ejecutivo de trafico", "Agente aduanal", "Administrador")
ROLES_VEN_COTEJO = ("Ejecutivo de trafico", "Agente aduanal", "Gerencia / Finanzas", "Administrador")
ROLES_VEN_COSTEO = ("Agente aduanal", "Gerencia / Finanzas", "Administrador")

def _puede_modificar_expediente(embarque, rol):
    if rol not in ROLES_REGISTRAN_DOCUMENTOS:
        return False
    if rol == "Administrador":
        return True
    return embarque["estatus"] != datos.ESTATUS[4]

def armar_expediente(id_embarque, rol):
    embarque = buscar_embarque(id_embarque)
    if embarque is None:
        return None

    ver_cotejo = rol in ROLES_VEN_COTEJO
    ver_costeo = rol in ROLES_VEN_COSTEO

    datos_generales = {
        "id": embarque["id"],
        "contenedor": embarque["contenedor"],
        "origen": embarque["origen"],
        "puerto_destino": embarque["puerto_destino"],
        "naviera": embarque["naviera"],
        "estatus": embarque["estatus"],
        "fecha_salida": embarque["fecha_salida"],
        "eta": embarque["eta"],
        "fecha_arribo": embarque["fecha_arribo"],
    }

    if ver_costeo:
        datos_generales["flete"] = embarque["flete"]
        datos_generales["honorarios"] = embarque["honorarios"]

    expediente = {
        "id": embarque["id"],
        "embarque": datos_generales,
        "historial": datos.listar_historial(id_embarque),
        "recepcion": obtener_recepcion_completa(id_embarque),
        "tipos": datos.TIPOS_DOCUMENTO,
        "puede_registrar": _puede_modificar_expediente(embarque, rol),
    }

    if ver_cotejo:
        expediente["validacion"] = validar_embarque(id_embarque)
        documentos = datos.listar_documentos(id_embarque)
        expediente["documentos"] = documentos
        faltantes = [t for t in datos.TIPOS_DOCUMENTO if t not in documentos]
        expediente["completitud"] = {
            "registrados": len(documentos),
            "total": len(datos.TIPOS_DOCUMENTO),
            "faltantes": faltantes,
        }

    if ver_costeo:
        expediente["costeo"] = calcular_costeo(id_embarque)

    return expediente

def registrar_documento(id_embarque, recibido, rol, usuario):
    embarque = buscar_embarque(id_embarque)
    if embarque is None:
        return None, ["El embarque no existe."], 404
    if not _puede_modificar_expediente(embarque, rol):
        return None, ["El expediente de un embarque entregado solo lo midifica el Administrador."], 403

    recibido = recibido or {}
    tipo = recibido.get("tipo")
    folio = _texto(recibido.get("folio"))
    fecha = recibido.get("fecha")
    observaciones = _texto(recibido.get("obeservaciones"))
    errores = []

    if tipo not in datos.TIPOS_DOCUMENTO:
        errores.append("El tipo de documento no es valido")
    if len(folio) < 1 or len(folio) > 50:
        errores.append("El folio es obligatorio (maximo 50 caracteres)")
    if not _fecha_valida(fecha):
        errores.append("La fecha no es valida")
    elif fecha > datos.fecha_referencia():
        errores.append("La fecha no puede ser futura")
    if len(observaciones) > 200:
        errores.append("Las observaciones no pueden pasar de 200 caracteres")
    if errores:
        return None, errores, 400

    try:
        id_usuario = datos.obtener_id_usuario(usuario)
        datos.guardar_documento(id_embarque, tipo, folio, fecha, observaciones, id_usuario)
    except Exception:
        traceback.print_exc()
        return None, ["No se puede guardar el documento en la base de datos."], 500

    return {"tipo": tipo}, [], 200

def eliminar_documento(id_embarque, tipo, rol):
    embarque = buscar_embarque(id_embarque)
    if embarque is None:
        return ["El embarque no existe."], 404
    if not _puede_modificar_expediente(embarque, rol):
        return["El expediente de un embarque entregado solo lo modifica el Administrador."], 403
    if tipo not in datos.listar_documentos(id_embarque):
        return["El documento no esta registrado."], 404

    try:
        datos.eliminar_documento(id_embarque, tipo)
    except Exception:
        traceback.print_exc()
        return["No se pudo eliminar el documento de la base de datos."], 500

    return [], 200

REPORTES = {
    "costos": "costos aterrizados por pieza",
    "demoras": "Demoras en puerto",
    "discrepancias": "Discrepancias",
}

def _embarques_para_reporte(estatus):
    lista = datos.listar_embarques()
    if estatus:
        lista = [e for e in lista if e["estatus"] == estatus]
    return lista

def _reporte_costos(lista):
    columnas = ["Embarque", "Contenedor", "Estatus", "SKU", "Cantidad", "Costo por pieza (USD)",
                "Costo por pieza (MXN)", "Costo aterrizado (USD)"]

    filas = []
    total = 0.0
    for e in lista:
        costeo = calcular_costeo(e["id"])
        for f in costeo["filas"]:
            filas.append([e["id"], e["contenedor"], e["estatus"], f["sku"], f["cantidad"],
                         f["por_pieza_usd"], f["por_pieza_mxn"], f["aterrizado"]])
            total += f["aterrizado"]
    resumen = "Costeo aterrizado total: USD " + format(total, ".2f") + " en " + str(len(filas)) + " renglon(es)."
    return columnas, filas, resumen

def _reporte_demoras(lista):
    columnas = ["Embarque", "Contenedor", "Puerto", "Estatus", "Fecha de arribo",
                "Dias en puerto", "Dias de demora", "Costo de demora (USD)"]
    filas = []
    total = 0
    for e in lista:
        if not e["fecha_arribo"]:
            continue
        ficha = calcular_ficha_rastreo(e)
        filas.append([e["id"], e["contenedor"], e["puerto_destino"], e["estatus"], e["fecha_arribo"],
                      ficha["dias_puerto"], ficha["dias_demora"], ficha["costo_demora"]])
        total += ficha["costo_demora"]
    resumen = "Costo de demora acumulado: USD " + str(total) + " en " + str(len(filas)) + " embarque(s) que llegaron a puerto."
    return columnas, filas, resumen

def _reporte_discrepancias(lista):
    columnas = ["Embarque", "Contenedor", "Estatus", "SKU", "Pedido", "Factura", "Diferencia pedido-factura",
                "Estado del cotejo", "Recibida", "Dañada", "Estado de la recepcion"]
    filas = []
    embarques_con_diferencias = set()
    for e in lista:
        cotejo = validar_embarque(e["id"])
        recepcion = obtener_recepcion_completa(e["id"])
        recibidas = {}

        if recepcion and recepcion["registrada"]:
            for r in recepcion["filas"]:
                recibidas[r["sku"]] = r
        for f in cotejo["filas"]:
            r = recibidas.get(f["sku"])
            estado_recepcion = r["estado"] if r else ""
            if f["estado"] == "Coincide" and estado_recepcion in ("", "Coincide"):
                continue
            filas.append([e["id"], e["contenedor"], e["estatus"], f["sku"], f["pedido"], f["factura"],
                          f["diferencia"], f["estado"], r["recibida"] if r else "", r["danada"] if r else "", estado_recepcion])
            embarques_con_diferencias.add(e["id"])
    resumen = str(len(filas)) + " diferencia(s) en " + str(len(embarques_con_diferencias)) + " embarque(s)."
    return columnas, filas, resumen

def generar_reporte(nombre, estatus):
    if nombre not in REPORTES:
        return None, ["El reporte no existe."], 404
    estatus = (estatus or "").strip()
    if estatus and estatus not in datos.ESTATUS:
        return None, ["El estatus no es valido."], 400

    lista = _embarques_para_reporte(estatus)
    if nombre == "costos":
        columnas, filas, resumen = _reporte_costos(lista)
    elif nombre == "demoras":
        columnas, filas, resumen = _reporte_demoras(lista)
    else:
        columnas, filas, resumen = _reporte_discrepancias(lista)

    return {
        "nombre": nombre,
        "titulo": REPORTES[nombre],
        "columnas": columnas,
        "filas": filas,
        "resumen": resumen
    }, [], 200