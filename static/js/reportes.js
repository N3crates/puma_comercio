const selectorReporte = document.getElementById("selector-reporte")
const filtroEstatus = document.getElementById("filtro-estatus")
const zonaReporte = document.getElementById("zona-reporte")
const tituloReporte = document.getElementById("titulo-reporte")
const resumenReporte = document.getElementById("resumen-reporte")
const cabeceraReporte = document.getElementById("cabecera-reporte")
const cuerpoReporte = document.getElementById("cuerpo-reporte")

function urlReporte(sufijo){
    return "/api/reportes/" + encodeURIComponent(selectorReporte.value) + sufijo +
            "?estatus=" + encodeURIComponent(filtroEstatus.value)
}

async function generar(){
    const respuesta = await enviarJSON(urlReporte(""), "GET")

    if(!respuesta.datos.ok){
        zonaReporte.classList.add("oculto")
        mostrarMensaje("error", respuesta.datos.mensajes)
        return
    }

    const r = respuesta.datos.reporte
    tituloReporte.textContent = r.titulo
    resumenReporte.textContent = r.resumen
    cabeceraReporte.innerHTML = ""
    r.columnas.forEach(function (columna){
        const th = document.createElement("th")
        th.textContent = columna
        cabeceraReporte.appendChild(th)
    })

    cuerpoReporte.innerHTML = ""
    r.filas.forEach(function(fila){
        const tr = document.createElement("tr")
        fila.forEach(function(valor){
            const td = document.createElement("td")
            td.textContent = valor
            tr.appendChild(td)
        })
        cuerpoReporte.appendChild(tr)
    })

    zonaReporte.classList.remove("oculto")
    if(r.filas.length === 0){
        mostrarMensaje("advertencia", "El reporte no tiene filas con ese filtro")
    }else{
        mostrarMensaje("exito", "Reporte generado: " + r.filas.length + " fila(s).")
    }
}

function exportar(){
    window.location.href = urlReporte("/csv")
}

document.getElementById("boton-generar").addEventListener("click", generar)
document.getElementById("boton-csv").addEventListener("click", exportar)