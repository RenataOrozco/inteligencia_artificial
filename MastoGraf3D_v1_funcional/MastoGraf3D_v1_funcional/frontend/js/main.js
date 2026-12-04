import { VolumeViewer } from './viewer.js';
import { initUI, updateVolumeInfo } from './ui.js';

document.addEventListener('DOMContentLoaded', async () => {
    console.log('🏥 MastoGraf 3D - Iniciando aplicación...');

    try {
        const viewer = new VolumeViewer('vtk-viewer');
        viewer.init();
        console.log('✅ Visor vtk.js inicializado');

        initUI(viewer);
        console.log('✅ Interfaz de usuario inicializada');

        await loadVolume(viewer);

        document.getElementById('loading-overlay').style.display = 'none';
        document.getElementById('status-text').textContent = 'Volumen cargado correctamente';

        console.log('🎉 MastoGraf 3D listo');

    } catch (error) {
        console.error('❌ Error al iniciar MastoGraf 3D:', error);
        document.getElementById('status-text').textContent = 'Error: ' + error.message;

        const overlay = document.getElementById('loading-overlay');
        overlay.innerHTML =
            '<p style="color: #ff4757; text-align: center; padding: 20px;">' +
            'Error al cargar: ' + error.message + '<br><br>' +
            '<small style="color: #a0a0a0;">Verifica que el servidor backend esté ejecutándose.</small>' +
            '</p>';
    }
});

async function loadVolume(viewer) {
    document.getElementById('status-text').textContent = 'Cargando volumen...';

    const response = await fetch('/api/volume');

    if (!response.ok) {
        throw new Error('Error al obtener el volumen: ' + response.status);
    }

    const dimHeader = response.headers.get('X-Volume-Dimensions');
    if (!dimHeader) {
        throw new Error('El servidor no envió las dimensiones del volumen (X-Volume-Dimensions)');
    }
    const dimensions = dimHeader.split(',').map(Number);

    const spacingHeader = response.headers.get('X-Volume-Spacing');
    if (!spacingHeader) {
        throw new Error('El servidor no envió el espaciado del volumen (X-Volume-Spacing)');
    }
    const spacing = spacingHeader.split(',').map(Number);

    const originHeader = response.headers.get('X-Volume-Origin');
    if (!originHeader) {
        throw new Error('El servidor no envió el origen del volumen (X-Volume-Origin)');
    }
    const origin = originHeader.split(',').map(Number);

    const buffer = await response.arrayBuffer();

    const expectedSize = dimensions[0] * dimensions[1] * dimensions[2] * 4;
    if (buffer.byteLength !== expectedSize) {
        console.warn(
            `Tamaño del buffer (${buffer.byteLength} bytes) no coincide con ` +
            `lo esperado (${expectedSize} bytes para ${dimensions.join('×')} vóxeles Float32)`
        );
    }

    viewer.loadVolume(buffer, dimensions, spacing, origin);

    updateVolumeInfo(dimensions, spacing, origin);

    console.log(`📊 Volumen cargado: ${dimensions.join('×')} vóxeles, ` +
        `buffer: ${(buffer.byteLength / 1024).toFixed(1)} KB`);
}

export { loadVolume };