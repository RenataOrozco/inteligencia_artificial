# MastoGraf 3D (Proyecto Euresty)

Visor web de volúmenes de mastografía tridimensional. El backend (FastAPI)
sirve un volumen 3D y el frontend lo dibuja con **vtk.js** (WebGL) mediante
*volume rendering*, con funciones de transferencia de color y opacidad,
cámara interactiva y una caja delimitadora (*bounding box*) sobre la región
que marca el detector.

> ⚠️ **Herramienta educativa. No sustituye un diagnóstico médico.**

## Requisitos

- Windows 10/11
- Python 3.12
- Un navegador con WebGL2 (Chrome, Edge o Firefox actuales)
- No se necesita internet para ejecutarlo: vtk.js viene incluido en `frontend/lib/`

## Cómo ejecutar (Windows)

Todos los comandos se escriben en PowerShell o CMD, **desde la carpeta raíz del proyecto**.

1. **Crear el entorno virtual** (solo la primera vez):
   ```
   py -3.12 -m venv .venv
   ```
2. **Activarlo**:
   ```
   .venv\Scripts\activate
   ```
3. **Instalar dependencias**:
   ```
   pip install -r backend\requirements.txt
   ```
4. **Generar el fantoma sintético** (crea `backend/data/phantom.npy` y `phantom_meta.json`):
   ```
   cd backend
   python generate_phantom.py
   ```
5. **Iniciar el servidor** (desde la carpeta `backend`):
   ```
   uvicorn main:app --host 0.0.0.0 --port 8080
   ```
6. Abrir <http://localhost:8080> en el navegador.

### Atajo

Haz doble clic en `iniciar.bat` (o ejecútalo desde la raíz). Activa `.venv`,
genera el fantoma si no existe y levanta uvicorn desde `backend` en el puerto 8080.
Los pasos 1 y 3 siguen siendo necesarios la primera vez.

## Qué hace cada archivo

| Archivo | Función |
|---|---|
| `iniciar.bat` | Activa el entorno virtual y arranca uvicorn en el puerto 8080. |
| `backend/main.py` | Aplicación FastAPI. `GET /api/volume` envía el volumen (Float32, little-endian, orden Fortran: x varía más rápido, como espera vtk.js) con dimensiones, espaciado y origen en los headers `X-Volume-*`. `POST /api/analyze` ejecuta el detector. `POST /api/upload` carga un DICOM. También sirve `frontend/`. |
| `backend/inference.py` | Detector de anomalías detrás de una interfaz (`BreastLesionDetector`). Incluye `HeuristicDensityDetector` (el activo) y `MonaiModelDetector` (solo un marcador, no funciona). `get_detector()` elige cuál se usa. |
| `backend/dicom_utils.py` | Lectura de DICOM con pydicom: archivo individual, multi-frame o serie; extrae espaciado, origen y dimensiones. |
| `backend/generate_phantom.py` | Genera el fantoma sintético de 128×128×64: grasa, tejido glandular, una masa densa en (80, 75, 35) y un cúmulo de microcalcificaciones. |
| `backend/requirements.txt` | Dependencias de Python con versiones fijas. |
| `backend/data/` | Volumen y metadatos generados (`phantom.npy`, `phantom_meta.json`). |
| `frontend/index.html` | Estructura de la interfaz de tres columnas. |
| `frontend/css/style.css` | Estilos (tema oscuro). |
| `frontend/js/main.js` | Punto de entrada: crea el visor, inicializa la interfaz y descarga el volumen. |
| `frontend/js/viewer.js` | Clase `VolumeViewer`: pipeline de vtk.js, funciones de transferencia, bounding box, cámara y contador de FPS. |
| `frontend/js/ui.js` | Sliders, botones, análisis, subida de DICOM, FPS y el panel «Datos de Graficación». |
| `frontend/lib/vtk.js` | vtk.js 32.2.0 (bundle UMD, crea el objeto global `vtk`) y su licencia. |

## Cómo modificar

- **Cambiar el detector de anomalías:** edita `get_detector()` en `backend/inference.py`
  y devuelve cualquier clase que implemente `BreastLesionDetector.detect(volume, spacing)`
  con `coordinates` (`[x_min, y_min, z_min, x_max, y_max, z_max]` en vóxeles),
  `confidence` y `model`. Los índices deben seguir el orden `(x, y, z)` del arreglo NumPy.
- **Ajustar el detector heurístico:** parámetros de `HeuristicDensityDetector` en `get_detector()`:
  `threshold` (densidad mínima de la masa, 150), `margin` (margen de la caja en vóxeles, 3),
  `calc_threshold` (densidad de las microcalcificaciones, 220) y `calc_distance` (distancia máxima
  en vóxeles para incluirlas en la caja, 15). La escala de la «confianza» está en
  `CONTRASTE_REFERENCIA` y `CONFIANZA_MAXIMA`.
- **Verificar el detector contra el fantoma:** `cd backend` y `python inference.py` imprime el IoU y
  la distancia entre centros respecto a la posición real guardada en `phantom_meta.json`. El mismo
  informe aparece en la consola del servidor cada vez que se pulsa «Analizar con IA».
- **Cambiar el fantoma:** edita las posiciones, radios y rangos de tejido en
  `generar_fantoma()` de `backend/generate_phantom.py` y vuelve a ejecutarlo.
- **Cambiar los colores o la opacidad por tejido:** `_setupColorTransferFunction()` y
  `updateTransferFunction()` en `frontend/js/viewer.js`.
- **Cambiar el puerto:** en `iniciar.bat` y en el comando de uvicorn.
- **Cambiar la versión de vtk.js:** descarga el bundle UMD de
  `https://unpkg.com/vtk.js@<versión>/vtk.js` y reemplaza `frontend/lib/vtk.js`. Usa el paquete
  `vtk.js`; el paquete `@kitware/vtk.js` publica un módulo ES que no funciona con una etiqueta
  `<script>` normal.
- **Si cambias el orden de los ejes del volumen:** el endpoint `/api/volume` envía con `order='F'`
  porque vtk.js espera x como eje más rápido.

## Limitaciones

- **Herramienta educativa.** No es un dispositivo médico, no está validada clínicamente y no
  sustituye el diagnóstico de un profesional de la salud.
- **Datos sintéticos.** El fantoma se genera con formas matemáticas y ruido aleatorio (semilla fija);
  no representa anatomía real. Los rangos de color por tejido son una convención de la demostración.
- **El «análisis IA» no es una red neuronal.** Lo que se ejecuta realmente es
  `HeuristicDensityDetector`, un detector de respaldo de reglas fijas: umbral absoluto de densidad
  (>= 150), componentes conectados con `scipy.ndimage.label`, selección del componente de mayor
  volumen, caja con margen de 3 vóxeles e inclusión de microcalcificaciones a menos de 15 vóxeles.
  No usa aprendizaje automático ni un modelo pre-entrenado. No existe un modelo público listo para
  usar para tomosíntesis de mama en 3D; `MonaiModelDetector` es solo un marcador de posición que
  lanza `NotImplementedError`.
- **La «confianza» no es una probabilidad.** Es el contraste entre la densidad media de la región
  y la mediana del tejido glandular (contraste 1,0 = 100%), penalizada si la región es muy pequeña
  y limitada a 95%. Con el fantoma da alrededor de 72%. No mide la probabilidad de que haya una
  lesión.
- **El umbral está calibrado para el fantoma.** Los valores 150 y 220 corresponden a la escala
  sintética (0-255). Con un volumen sin vóxeles >= 150 (por ejemplo un DICOM con otra escala) el
  detector usa como respaldo el percentil 99 del tejido, sin ninguna garantía de acierto.
- **Precisión sobre el fantoma.** La caja detectada está centrada en la masa (distancia entre
  centros 0). El IoU es de aproximadamente 0,44 porque la caja incluye 3 vóxeles de margen por lado
  (25 frente a 19 vóxeles); sin margen coincidiría casi por completo. El fantoma es muy fácil: una
  esfera muy densa sobre tejido mucho menos denso. No dice nada sobre datos reales.
- **DICOM.** La carga acepta un solo archivo (2D o multi-frame) y no hace corrección de orientación
  ni conversión a unidades reales (HU u otras). Los metadatos de espaciado se toman tal cual del
  archivo. Las pruebas se hicieron con el fantoma sintético, no con DICOM reales.
- **Un solo volumen en memoria**, compartido por todos los usuarios; sin autenticación y con CORS
  abierto (pensado para uso local).
- **Rendimiento.** El volume rendering depende de la GPU y de WebGL2. vtk.js solo renderiza cuando
  algo cambia, así que el contador de FPS muestra «--» en reposo.
