let ultimasCoordenadas = null;

let viewerRef = null;

export function initUI(viewer) {
    viewerRef = viewer;

    _initSliders(viewer);
    _initCameraButtons(viewer);
    _initAnalysisButton(viewer);
    _initBoundingBoxToggle(viewer);
    _initFileUpload(viewer);
    _initResizeHandler(viewer);
    _initFpsCounter(viewer);
    _initGraphicsData(viewer);
}

function _initGraphicsData(viewer) {
    const panel = document.getElementById('graphics-data');
    const el = {
        pos: document.getElementById('gd-cam-pos'),
        focal: document.getElementById('gd-cam-focal'),
        angle: document.getElementById('gd-cam-angle'),
        dist: document.getElementById('gd-cam-dist'),
        bbox: document.getElementById('gd-bbox'),
    };
    const fmt = (v) => `(${v.map(n => n.toFixed(1)).join(', ')})`;

    function actualizar() {
        if (!panel.open) return;

        const cam = viewer.getCameraData();
        if (cam) {
            el.pos.textContent = fmt(cam.position);
            el.focal.textContent = fmt(cam.focalPoint);
            el.angle.textContent = `${cam.viewAngle.toFixed(1)}°`;
            el.dist.textContent = cam.distance.toFixed(1);
        }

        if (viewer.bboxVoxel && viewer.bboxWorld) {
            const ejes = ['X', 'Y', 'Z'];
            const lineas = [];
            ejes.forEach((eje, i) => {
                const o = viewer.origin[i], s = viewer.spacing[i];
                const vMin = viewer.bboxVoxel[i], vMax = viewer.bboxVoxel[i + 3];
                lineas.push(
                    `${eje} min: ${o} + ${vMin} × ${s} = ${viewer.bboxWorld[i].toFixed(2)} mm`,
                    `${eje} max: ${o} + ${vMax} × ${s} = ${viewer.bboxWorld[i + 3].toFixed(2)} mm`
                );
            });
            el.bbox.textContent = lineas.join('\n');
        } else {
            el.bbox.textContent = 'Sin caja (ejecuta el análisis IA)';
        }
    }

    viewer.onFrame = actualizar;
    panel.addEventListener('toggle', actualizar);
}

function _initFpsCounter(viewer) {
    const fpsEl = document.getElementById('status-fps');
    viewer.onFps = (fps) => {
        fpsEl.textContent = fps === null ? 'FPS: --' : `FPS: ${Math.round(fps)}`;
    };
}

function _initSliders(viewer) {
    const sliderFat = document.getElementById('slider-fat');
    const sliderGlandular = document.getElementById('slider-glandular');
    const sliderAnomaly = document.getElementById('slider-anomaly');

    const valFat = document.getElementById('val-fat');
    const valGlandular = document.getElementById('val-glandular');
    const valAnomaly = document.getElementById('val-anomaly');

    function actualizarTransferencia() {
        const fat = parseInt(sliderFat.value) / 100;
        const glandular = parseInt(sliderGlandular.value) / 100;
        const anomaly = parseInt(sliderAnomaly.value) / 100;

        valFat.textContent = `${sliderFat.value}%`;
        valGlandular.textContent = `${sliderGlandular.value}%`;
        valAnomaly.textContent = `${sliderAnomaly.value}%`;

        viewer.updateTransferFunction(fat, glandular, anomaly);
    }

    sliderFat.addEventListener('input', actualizarTransferencia);
    sliderGlandular.addEventListener('input', actualizarTransferencia);
    sliderAnomaly.addEventListener('input', actualizarTransferencia);

    document.getElementById('btn-reset-opacity').addEventListener('click', () => {
        sliderFat.value = 0;
        sliderGlandular.value = 40;
        sliderAnomaly.value = 90;
        actualizarTransferencia();
    });

    console.log('🎚️ Sliders de opacidad inicializados');
}

function _initCameraButtons(viewer) {
    const btnRotate = document.getElementById('btn-rotate');
    const btnZoom = document.getElementById('btn-zoom');
    const btnPan = document.getElementById('btn-pan');
    const btnReset = document.getElementById('btn-reset');

    const modeButtons = [btnRotate, btnZoom, btnPan];

    function setActiveMode(activeBtn) {
        modeButtons.forEach(btn => btn.classList.remove('active'));
        activeBtn.classList.add('active');
    }

    btnRotate.addEventListener('click', () => {
        setActiveMode(btnRotate);
        document.getElementById('status-text').textContent = 'Modo: Rotar (arrastrar con ratón)';
    });

    btnZoom.addEventListener('click', () => {
        setActiveMode(btnZoom);
        document.getElementById('status-text').textContent = 'Modo: Zoom (rueda del ratón)';
    });

    btnPan.addEventListener('click', () => {
        setActiveMode(btnPan);
        document.getElementById('status-text').textContent = 'Modo: Pan (Shift + arrastrar)';
    });

    btnReset.addEventListener('click', () => {
        viewer.resetCamera();
        setActiveMode(btnRotate);
        document.getElementById('status-text').textContent = 'Vista reiniciada';
    });

    console.log('📷 Botones de cámara inicializados');
}

function _initAnalysisButton(viewer) {
    const btnAnalyze = document.getElementById('btn-analyze');
    const resultsContainer = document.getElementById('analysis-results');
    const resultStatus = document.getElementById('result-status');
    const resultModel = document.getElementById('result-model');
    const resultConfidence = document.getElementById('result-confidence');
    const resultCoords = document.getElementById('result-coords');
    const resultDetails = document.getElementById('result-details');
    const bboxToggle = document.getElementById('toggle-bbox');
    const bboxStatus = document.getElementById('bbox-status');

    btnAnalyze.addEventListener('click', async () => {
        btnAnalyze.classList.add('loading');
        btnAnalyze.textContent = 'Analizando...';
        btnAnalyze.disabled = true;
        document.getElementById('status-text').textContent = 'Ejecutando análisis IA...';

        try {
            const response = await fetch('/api/analyze', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
            });

            if (!response.ok) {
                throw new Error(`Error del servidor: ${response.status} ${response.statusText}`);
            }

            const data = await response.json();
            const coords = data.coordinates;
            const sinRegion = data.has_anomaly === false || (data.confidence === 0 && coords.every(c => c === 0));

            resultStatus.textContent = data.status || (
                sinRegion
                    ? 'Sin anomalías detectadas'
                    : 'Región sospechosa detectada — requiere valoración médica'
            );
            resultStatus.className = sinRegion
                ? 'result-status status-clear'
                : 'result-status status-alert';

            resultModel.textContent = data.model || 'Desconocido';
            const confidencePct = (data.confidence * 100).toFixed(1);
            resultConfidence.textContent = `${confidencePct}%`;

            if (sinRegion) {
                resultConfidence.style.color = '#2e7d32';
            } else if (data.confidence >= 0.8) {
                resultConfidence.style.color = '#c2185b';
            } else if (data.confidence >= 0.5) {
                resultConfidence.style.color = '#e65100';
            } else {
                resultConfidence.style.color = '#2e7d32';
            }

            resultCoords.textContent = sinRegion
                ? 'Ninguna región marcada'
                : `Min: (${coords[0]}, ${coords[1]}, ${coords[2]}) | Max: (${coords[3]}, ${coords[4]}, ${coords[5]})`;

            const d = data.details;
            resultDetails.textContent = d
                ? `Vóxeles de la región: ${d.component_voxels} | densidad media: ${d.component_mean_density}` +
                  (d.confidence_note ? ` | ${d.confidence_note}` : '')
                : '';

            resultsContainer.style.display = 'block';

            if (sinRegion) {
                ultimasCoordenadas = null;
                viewer.hideBoundingBox();
                bboxToggle.checked = false;
                bboxStatus.textContent = 'OFF';
                bboxStatus.className = 'badge badge-off';
                document.getElementById('status-text').textContent = 'Análisis completado - Sin anomalías detectadas';
                return;
            }

            ultimasCoordenadas = coords;
            viewer.showBoundingBox(coords);
            bboxToggle.checked = true;
            bboxStatus.textContent = 'ON';
            bboxStatus.className = 'badge badge-on';

            document.getElementById('status-text').textContent =
                `Análisis completado - Confianza estimada: ${confidencePct}%`;

        } catch (error) {
            console.error('❌ Error en análisis IA:', error);
            document.getElementById('status-text').textContent = `Error en análisis: ${error.message}`;

            resultsContainer.style.display = 'block';
            resultStatus.textContent = 'Error durante el análisis';
            resultStatus.className = 'result-status status-error';
            resultModel.textContent = 'Error';
            resultConfidence.textContent = '-';
            resultConfidence.style.color = '#c62828';
            resultCoords.textContent = error.message;
            resultDetails.textContent = '';
        } finally {
            btnAnalyze.classList.remove('loading');
            btnAnalyze.textContent = 'Analizar con IA';
            btnAnalyze.disabled = false;
        }
    });

    console.log('🧠 Botón de análisis IA inicializado');
}

function _initBoundingBoxToggle(viewer) {
    const toggle = document.getElementById('toggle-bbox');
    const bboxStatus = document.getElementById('bbox-status');

    function sincronizarBadge() {
        bboxStatus.textContent = toggle.checked ? 'ON' : 'OFF';
        bboxStatus.className = toggle.checked ? 'badge badge-on' : 'badge badge-off';
    }

    toggle.addEventListener('change', () => {
        sincronizarBadge();

        if (toggle.checked) {
            if (ultimasCoordenadas) {
                viewer.showBoundingBox(ultimasCoordenadas);
            }
        } else {
            viewer.hideBoundingBox();
        }
    });

    sincronizarBadge();

    console.log('📦 Toggle de Bounding Box inicializado');
}

function _initFileUpload(viewer) {
    const fileInput = document.getElementById('file-upload');
    const uploadStatus = document.getElementById('upload-status');
    const resultsContainer = document.getElementById('analysis-results');
    const bboxToggle = document.getElementById('toggle-bbox');
    const bboxStatus = document.getElementById('bbox-status');

    fileInput.addEventListener('change', async (event) => {
        const file = event.target.files[0];
        if (!file) return;

        uploadStatus.textContent = `Subiendo: ${file.name}...`;
        uploadStatus.style.color = '#d81b60';
        document.getElementById('status-text').textContent = 'Subiendo archivo DICOM...';

        try {
            const formData = new FormData();
            formData.append('file', file);

            const response = await fetch('/api/upload', {
                method: 'POST',
                body: formData,
            });

            if (!response.ok) {
                throw new Error(`Error del servidor: ${response.status}`);
            }

            const data = await response.json();

            uploadStatus.textContent = `${data.message || 'Archivo subido correctamente'}`;
            uploadStatus.style.color = '#2e7d32';

            ultimasCoordenadas = null;
            viewer.hideBoundingBox();
            resultsContainer.style.display = 'none';
            bboxToggle.checked = false;
            bboxStatus.textContent = 'OFF';
            bboxStatus.className = 'badge badge-off';

            document.getElementById('status-text').textContent = 'Recargando volumen...';
            document.getElementById('loading-overlay').style.display = 'flex';

            const { loadVolume } = await import('./main.js');
            await loadVolume(viewer);

            document.getElementById('loading-overlay').style.display = 'none';
            document.getElementById('status-text').textContent = 'Nuevo volumen cargado correctamente';

            if (data.dimensions && data.spacing) {
                updateVolumeInfo(
                    data.dimensions,
                    data.spacing,
                    [0.0, 0.0, 0.0]
                );
            }

        } catch (error) {
            console.error('❌ Error al subir archivo:', error);
            uploadStatus.textContent = `Error: ${error.message}`;
            uploadStatus.style.color = '#c62828';
            document.getElementById('status-text').textContent = 'Error al subir archivo';
            document.getElementById('loading-overlay').style.display = 'none';
        }

        fileInput.value = '';
    });

    console.log('📂 Carga de archivos DICOM inicializada');
}

function _initResizeHandler(viewer) {
    let resizeTimeout = null;

    window.addEventListener('resize', () => {
        if (resizeTimeout) {
            clearTimeout(resizeTimeout);
        }

        resizeTimeout = setTimeout(() => {
            viewer.resize();
            console.log('↔️ Visor redimensionado');
        }, 150);
    });

    console.log('↔️ Manejador de redimensionamiento inicializado');
}

export function updateVolumeInfo(dimensions, spacing, origin) {
    document.getElementById('info-dimensions').textContent =
        `${dimensions[0]} × ${dimensions[1]} × ${dimensions[2]}`;

    document.getElementById('info-spacing').textContent =
        `${spacing[0].toFixed(2)} × ${spacing[1].toFixed(2)} × ${spacing[2].toFixed(2)} mm`;

    document.getElementById('info-origin').textContent =
        `(${origin[0].toFixed(1)}, ${origin[1].toFixed(1)}, ${origin[2].toFixed(1)})`;

    console.log(`ℹ️ Info del volumen actualizada: ${dimensions.join('×')}`);
}