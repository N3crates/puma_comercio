const idEmbarque = document.getElementById("datos-pagina").dataset.id
const tituloExpediente = document.getElementById("titulo-expediente")
const contenidoExpediente = document.getElementById("contenido-expediente")
const datosFicha = document.getElementById("datos-ficha")
const seccionCompletitud = document.getElementById("seccion-completitud")
const textoCompletitud = document.getElementById("texto-completitud")
const textoFaltantes = document.getElementById("texto-faltantes")
const seccionDocumentos = document.getElementById("seccion-documentos")
const cuerpoDocumentos = document.getElementById("cuerpo-documentos")
const formDocumento = document.getElementById("form-documento")
const docTipo = document.getElementById("doc-tipo")
const docFolio = document.getElementById("doc-folio")
const docFecha = document.getElementById("doc-fecha")
const docObservaciones = document.getElementById("doc-observaciones")
const seccionCotejo = document.getElementById("seccion-cotejo")
const textoCotejo = document.getElementById("texto-cotejo")
const cuerpoCotejo = document.getElementById("cuerpo-cotejo")
const seccionCosteo = document.getElementById("seccion-costeo")
const cuerpoCosteo = document.getElementById("cuerpo-costeo")
const totalCosteo = document.getElementById("total-costeo")
const cuerpoHistorial = document.getElementById("cuerpo-historial")
const textoRecepcion = document.getElementById("texto-recepcion")
const tablaRecepcion = document.getElementById("tabla-recepcion")
const cuerpoRecepcion = document.getElementById("cuerpo-recepcion")

function agregarCelda(fila, valor) {
    const td = document.createElement("td")
    td.textContent = valor
    fila.appendChild(td)
    return td
}

function agregarDato(etiqueta, valor) {
    const caja = document.createElement("div")
    caja.className = "dato-ficha"

    const pequeno = document.createElement("small")
    pequeno.textContent = etiqueta
    
    const fuerte = document.createElement("strong")
    fuerte.textContent = valor
    caja.appendChild(pequeno)
    caja.appendChild(fuerte)
    datosFicha.appendChild(caja)
}

function crearBoton(texto, clase, accion) {
    const boton = document.createElement("button")
    boton.type = "button"
    boton.className = "boton " + clase + " boton-chico"
    boton.textContent = texto
    boton.addEventListener("click", accion)
    return boton
}

function claseEstado(estado) {
    const clases = { "Coincide": "coincide", "Faltante": "faltante", "Excedente": "excedente", "Con daños": "danos" }
    return "estado estado-" + (clases[estado] || "")
}

function fechaLocal() {
    const hoy = new Date()
    return hoy.getFullYear() + "-" + String(hoy.getMonth() + 1).padStart(2, "0") + "-" + String(hoy.getDate()).padStart(2, "0")
}

function limpiarFormulario() {
    docFolio.value = ""
    docFecha.value = fechaLocal()
    docObservaciones.value = ""
}

function mostrarDatosGenerales(e) {
    datosFicha.innerHTML = ""
    agregarDato("Contenedor", e.contenedor)
    agregarDato("Estatus", e.estatus)
    agregarDato("Naviera", e.naviera)
    agregarDato("Origen", e.origen)
    agregarDato("Puerto de destino", e.puerto_destino)
    agregarDato("Fecha de salida", e.fecha_salida)
    agregarDato("ETA", e.eta)
    agregarDato("Fecha de arribo", e.fecha_arribo || "Aún no llega")
    
    if (e.flete !== undefined) {
        agregarDato("Flete (USD)", e.flete)
        agregarDato("Honorarios (USD)", e.honorarios)
    }
}

function mostrarCompletitud(c) {
    textoCompletitud.textContent = c.registrados + " de " + c.total + " documentos registrados."
    
    if (c.faltantes.length === 0) {
        textoFaltantes.textContent = "El expediente está completo."
        textoFaltantes.className = "usuario-activo"
    } else {
        textoFaltantes.textContent = "Faltan: " + c.faltantes.join(", ") + "."
        textoFaltantes.className = "usuario-inactivo"
    }
}

function mostrarDocumentos(ex) {
    cuerpoDocumentos.innerHTML = ""
    ex.tipos.forEach(function (tipo) {
        const d = ex.documentos[tipo]
        const tr = document.createElement("tr")
        agregarCelda(tr, tipo)

        const celdaEstado = agregarCelda(tr, d ? "Registrado" : "Falta")
        celdaEstado.className = d ? "usuario-activo" : "usuario-inactivo"

        agregarCelda(tr, d ? d.folio : "-")
        agregarCelda(tr, d ? d.fecha : "-")
        agregarCelda(tr, d ? d.observaciones : "-")
        agregarCelda(tr, d ? d.usuario : "-")

        const acciones = document.createElement("td")
        acciones.className = "no-imprimir"
    
        if (ex.puede_registrar) {
            acciones.appendChild(crearBoton(d ? "Editar" : "Registrar", "boton-claro", function () {
                docTipo.value = tipo
                docFolio.value = d ? d.folio : ""
                docFecha.value = d ? d.fecha : fechaLocal()
                docObservaciones.value = d ? d.observaciones : ""
                formDocumento.scrollIntoView({ behavior: "smooth" })
            }))
    
            if (d) {
                acciones.appendChild(crearBoton("Quitar", "boton-claro", function () {
                    quitarDocumento(tipo)
                }))
            }
        }
    
        tr.appendChild(acciones)
        cuerpoDocumentos.appendChild(tr)
    })

    docTipo.innerHTML = ""
    ex.tipos.forEach(function (tipo) {
        const opcion = document.createElement("option")
        opcion.value = tipo
        opcion.textContent = tipo
        docTipo.appendChild(opcion)
    })

    if (ex.puede_registrar) {
        formDocumento.classList.remove("oculto")
        if (docFecha.value === "") docFecha.value = fechaLocal()
    } else {
        formDocumento.classList.add("oculto")
    }
}

function mostrarCotejo(v) {
    textoCotejo.textContent = v.validado ? "Todos los SKUs coinciden con la factura." : v.discrepancias + " SKU(s) con diferencias respecto a la factura."
    cuerpoCotejo.innerHTML = ""
    v.filas.forEach(function (f) {
        const tr = document.createElement("tr")
        agregarCelda(tr, f.sku)
        agregarCelda(tr, f.pedido)
        agregarCelda(tr, f.factura)
        agregarCelda(tr, f.diferencia)

        const celda = agregarCelda(tr, f.estado)
        celda.className = claseEstado(f.estado)
        cuerpoCotejo.appendChild(tr)
    })
}

function mostrarCosteo(c) {
    cuerpoCosteo.innerHTML = ""
    c.filas.forEach(function (f) {
        const tr = document.createElement("tr")
        const valores = [f.sku, f.cantidad, f.fraccion, f.valor_origen, f.flete, f.honorarios, f.igi, f.dta, f.aterrizado, f.por_pieza_usd]
        valores.forEach(function (valor) {
            agregarCelda(tr, valor)
        })
        cuerpoCosteo.appendChild(tr)
    })
    totalCosteo.textContent = "Costo aterrizado total: USD " + c.total_usd.toFixed(2) +    "  |  MXN " + c.total_mxn.toFixed(2) + " (tipo de cambio " + c.tipo_cambio + ")"
}

function mostrarHistorial(lista) {
    cuerpoHistorial.innerHTML = ""
    lista.forEach(function (h) {
        const tr = document.createElement("tr")
        agregarCelda(tr, h.fecha)
        agregarCelda(tr, h.estatus)
        agregarCelda(tr, h.usuario)
        agregarCelda(tr, h.comentario)
        cuerpoHistorial.appendChild(tr)
    })
}

function mostrarRecepcion(r) {
    cuerpoRecepcion.innerHTML = ""
    if (!r || !r.registrada) {
        textoRecepcion.textContent = "La recepción de este embarque aún no se ha registrado."
        tablaRecepcion.classList.add("oculto")
        return
    }

    textoRecepcion.textContent = "Registrada el " + r.fecha + " por " + r.usuario + (r.observaciones ? ". Observaciones: " + r.observaciones : ".")
    tablaRecepcion.classList.remove("oculto")
    r.filas.forEach(function (f) {
        const tr = document.createElement("tr")
        agregarCelda(tr, f.sku)
        agregarCelda(tr, f.descripcion)
        agregarCelda(tr, f.factura)
        agregarCelda(tr, f.recibida)
        agregarCelda(tr, f.danada)
        agregarCelda(tr, f.diferencia)
        
        const celda = agregarCelda(tr, f.estado)
        celda.className = claseEstado(f.estado)
        cuerpoRecepcion.appendChild(tr)
    })
}

async function cargar() {
    const respuesta = await enviarJSON("/api/expediente/" + encodeURIComponent(idEmbarque), "GET")

    if (!respuesta.datos.ok) {
        contenidoExpediente.classList.add("oculto")
        mostrarMensaje("error", respuesta.datos.mensajes)
        return
    }

    const ex = respuesta.datos.expediente
    tituloExpediente.textContent = "Expediente de " + ex.embarque.id
    mostrarDatosGenerales(ex.embarque)

    if (ex.completitud) {
        mostrarCompletitud(ex.completitud)
        seccionCompletitud.classList.remove("oculto")
    } else {
        seccionCompletitud.classList.add("oculto")
    }

    if (ex.documentos) {
        mostrarDocumentos(ex)
        seccionDocumentos.classList.remove("oculto")
    } else {
        seccionDocumentos.classList.add("oculto")
    }

    if (ex.validacion) {
        mostrarCotejo(ex.validacion)
        seccionCotejo.classList.remove("oculto")
    } else {
        seccionCotejo.classList.add("oculto")
    }

    if (ex.costeo) {
        mostrarCosteo(ex.costeo)
        seccionCosteo.classList.remove("oculto")
    } else {
        seccionCosteo.classList.add("oculto")
    }

    mostrarHistorial(ex.historial)
    mostrarRecepcion(ex.recepcion)
    contenidoExpediente.classList.remove("oculto")
}

async function guardarDocumento(evento) {
    evento.preventDefault()

    const respuesta = await enviarJSON("/api/expediente/" + encodeURIComponent(idEmbarque) + "/documentos", "PUT", {
        tipo: docTipo.value,
        folio: docFolio.value,
        fecha: docFecha.value,
        observaciones: docObservaciones.value
    })

    if (!respuesta.datos.ok) {
        mostrarMensaje("error", respuesta.datos.mensajes)
        return
    }

    limpiarFormulario()
    await cargar()
    mostrarMensaje("exito", respuesta.datos.mensajes)
}

async function quitarDocumento(tipo) {
    if (!window.confirm("¿Quitar «" + tipo + "» del expediente?")) return

    const respuesta = await enviarJSON("/api/expediente/" + encodeURIComponent(idEmbarque) + "/documentos/" + encodeURIComponent(tipo), "DELETE")

    if (!respuesta.datos.ok) {
        mostrarMensaje("error", respuesta.datos.mensajes)
        return
    }

    await cargar()
    mostrarMensaje("exito", respuesta.datos.mensajes)
}

formDocumento.addEventListener("submit", guardarDocumento)
document.getElementById("boton-limpiar-doc").addEventListener("click", limpiarFormulario)
document.getElementById("boton-imprimir").addEventListener("click", function () {
    window.print()
})

cargar()