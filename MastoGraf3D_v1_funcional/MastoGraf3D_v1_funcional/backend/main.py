import os
import json

import numpy as np
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from inference import get_detector, imprimir_verificacion
from dicom_utils import process_uploaded_dicom

volumen_actual: np.ndarray = None

metadatos_actual: dict = None

detector = get_detector()

app = FastAPI(
    title="MastoGraf3D API",
    description="API para visualización y análisis de volúmenes mamarios 3D",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[
        "X-Volume-Dimensions",
        "X-Volume-Spacing",
        "X-Volume-Origin"
    ]
)


@app.on_event("startup")
async def cargar_datos_iniciales():
    global volumen_actual, metadatos_actual

    print("=" * 60)
    print("  MastoGraf3D - Iniciando servidor backend")
    print("=" * 60)

    directorio_base = os.path.dirname(os.path.abspath(__file__))
    ruta_volumen = os.path.join(directorio_base, "data", "phantom.npy")
    ruta_meta = os.path.join(directorio_base, "data", "phantom_meta.json")

    if os.path.exists(ruta_volumen) and os.path.exists(ruta_meta):
        try:
            volumen_actual = np.load(ruta_volumen).astype(np.float32)

            with open(ruta_meta, 'r', encoding='utf-8') as f:
                metadatos_actual = json.load(f)

            print(f"\n✓ Fantoma cargado exitosamente:")
            print(f"  Archivo: {ruta_volumen}")
            print(f"  Dimensiones: {volumen_actual.shape}")
            print(f"  Espaciado: {metadatos_actual.get('spacing', 'N/A')} mm")
            print(f"  Rango de valores: [{volumen_actual.min():.1f}, {volumen_actual.max():.1f}]")
            print(f"  Tamaño en memoria: {volumen_actual.nbytes / 1024:.1f} KB")

        except Exception as e:
            print(f"\n⚠ Error al cargar el fantoma: {e}")
            _crear_volumen_vacio()
    else:
        print(f"\n⚠ ADVERTENCIA: No se encontraron los archivos del fantoma.")
        print(f"  Esperado: {ruta_volumen}")
        print(f"  Ejecute 'python generate_phantom.py' para generarlo.")
        _crear_volumen_vacio()

    print(f"\n✓ Detector activo: {detector.model_name}")
    print(f"\n{'=' * 60}")
    print(f"  Servidor listo en http://0.0.0.0:8080")
    print(f"{'=' * 60}\n")


def _crear_volumen_vacio():
    global volumen_actual, metadatos_actual

    print("  Creando volumen vacío de respaldo (16x16x8)...")
    volumen_actual = np.zeros((16, 16, 8), dtype=np.float32)
    metadatos_actual = {
        "dimensions": [16, 16, 8],
        "spacing": [1.0, 1.0, 1.0],
        "origin": [0.0, 0.0, 0.0],
        "description": "Volumen vacío de respaldo"
    }


@app.get("/api/volume")
async def obtener_volumen():
    global volumen_actual, metadatos_actual

    if volumen_actual is None:
        raise HTTPException(
            status_code=404,
            detail="No hay volumen cargado. Ejecute generate_phantom.py o suba un archivo DICOM."
        )

    dims = metadatos_actual.get('dimensions', list(volumen_actual.shape))
    dims_str = ",".join(str(int(d)) for d in dims)

    spacing = metadatos_actual.get('spacing', [1.0, 1.0, 1.0])
    spacing_str = ",".join(str(float(s)) for s in spacing)

    origin = metadatos_actual.get('origin', [0.0, 0.0, 0.0])
    origin_str = ",".join(str(float(o)) for o in origin)

    volumen_bytes = volumen_actual.astype('<f4').tobytes(order='F')

    return Response(
        content=volumen_bytes,
        media_type="application/octet-stream",
        headers={
            "X-Volume-Dimensions": dims_str,
            "X-Volume-Spacing": spacing_str,
            "X-Volume-Origin": origin_str
        }
    )


@app.post("/api/analyze")
async def analizar_volumen():
    global volumen_actual, metadatos_actual

    if volumen_actual is None:
        raise HTTPException(
            status_code=404,
            detail="No hay volumen cargado para analizar."
        )

    spacing = tuple(metadatos_actual.get('spacing', [1.0, 1.0, 1.0]))

    print(f"\n[Análisis] Ejecutando {detector.model_name}...")
    print(f"  Volumen: {volumen_actual.shape}, Espaciado: {spacing}")

    try:
        resultado = detector.detect(volumen_actual, spacing)

        print(f"  Resultado: confianza={resultado['confidence']:.4f}")
        print(f"  Coordenadas: {resultado['coordinates']}")

        imprimir_verificacion(resultado, metadatos_actual)

        return JSONResponse(content=resultado)

    except Exception as e:
        print(f"  Error en la detección: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error durante el análisis: {str(e)}"
        )


@app.post("/api/upload")
async def subir_dicom(file: UploadFile = File(...)):
    global volumen_actual, metadatos_actual

    print(f"\n[Upload] Recibiendo archivo: {file.filename}")

    try:
        contenido = await file.read()
        print(f"  Tamaño: {len(contenido) / 1024:.1f} KB")

        volumen_nuevo, metadatos_nuevos = process_uploaded_dicom(
            contenido, file.filename
        )

        volumen_actual = volumen_nuevo
        metadatos_actual = metadatos_nuevos

        print(f"  ✓ Archivo procesado exitosamente")
        print(f"  Dimensiones: {volumen_actual.shape}")
        print(f"  Espaciado: {metadatos_actual.get('spacing', 'N/A')}")

        return JSONResponse(content={
            "status": "ok",
            "dimensions": metadatos_actual['dimensions'],
            "spacing": metadatos_actual['spacing'],
            "message": f"Archivo '{file.filename}' cargado exitosamente. "
                       f"Dimensiones: {metadatos_actual['dimensions']}"
        })

    except ValueError as e:
        print(f"  ✗ Error de procesamiento: {e}")
        raise HTTPException(status_code=400, detail=str(e))

    except Exception as e:
        print(f"  ✗ Error inesperado: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error interno al procesar el archivo: {str(e)}"
        )


directorio_frontend = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",
    "frontend"
)

if os.path.isdir(directorio_frontend):
    app.mount("/", StaticFiles(directory=directorio_frontend, html=True), name="frontend")
    print(f"  Frontend montado desde: {directorio_frontend}")
else:
    print(f"  ⚠ Directorio del frontend no encontrado: {directorio_frontend}")
    print(f"    Los archivos estáticos no se servirán.")


if __name__ == "__main__":
    import uvicorn

    print("\nIniciando servidor MastoGraf3D...")
    print("Acceda al visor en: http://localhost:8080\n")

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        reload=True
    )