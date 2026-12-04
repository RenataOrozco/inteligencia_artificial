const vtkGenericRenderWindow = vtk.Rendering.Misc.vtkGenericRenderWindow;
const vtkVolume = vtk.Rendering.Core.vtkVolume;
const vtkVolumeMapper = vtk.Rendering.Core.vtkVolumeMapper;
const vtkImageData = vtk.Common.DataModel.vtkImageData;
const vtkDataArray = vtk.Common.Core.vtkDataArray;
const vtkColorTransferFunction = vtk.Rendering.Core.vtkColorTransferFunction;
const vtkPiecewiseFunction = vtk.Common.DataModel.vtkPiecewiseFunction;

const vtkCubeSource = vtk.Filters.Sources.vtkCubeSource;
const vtkMapper = vtk.Rendering.Core.vtkMapper;
const vtkActor = vtk.Rendering.Core.vtkActor;

export class VolumeViewer {
    constructor(containerId) {
        this.containerId = containerId;
        this.container = null;

        this.genericRenderWindow = null;
        this.renderer = null;
        this.renderWindow = null;

        this.volume = null;
        this.volumeMapper = null;
        this.imageData = null;

        this.colorTransferFunction = null;
        this.opacityFunction = null;

        this.bboxActor = null;
        this.bboxGlowActor = null;
        this.bboxCubeSource = null;
        this.bboxGlowCubeSource = null;

        this.dimensions = null;
        this.spacing = null;
        this.origin = null;

        this.volumeLoaded = false;

        this.onFps = null;
        this.onFrame = null;

        this.bboxVoxel = null;
        this.bboxWorld = null;
        this._frameCount = 0;
        this._fpsTimer = null;
        this._lastFpsTime = 0;
        this._renderSub = null;
        this._contarEnRender = false;
    }

    _iniciarContadorFps() {
        const interactor = this.renderWindow.getInteractor();
        if (interactor) {
            this._renderSub = interactor.onRenderEvent(() => this._registrarFrame());
        } else {
            this._contarEnRender = true;
        }

        this._lastFpsTime = performance.now();
        this._fpsTimer = setInterval(() => {
            const ahora = performance.now();
            const segundos = (ahora - this._lastFpsTime) / 1000;
            const fps = this._frameCount > 0 ? this._frameCount / segundos : null;
            this._frameCount = 0;
            this._lastFpsTime = ahora;
            if (this.onFps) this.onFps(fps);
        }, 500);
    }

    _registrarFrame() {
        this._frameCount++;
        if (this.onFrame) this.onFrame();
    }

    init() {
        this.container = document.getElementById(this.containerId);
        if (!this.container) {
            throw new Error(`No se encontró el contenedor con ID: ${this.containerId}`);
        }

        this.genericRenderWindow = vtkGenericRenderWindow.newInstance();
        this.genericRenderWindow.setContainer(this.container);

        this.genericRenderWindow.resize();

        this.renderer = this.genericRenderWindow.getRenderer();
        this.renderWindow = this.genericRenderWindow.getRenderWindow();

        this.renderer.setBackground(0.1, 0.1, 0.15);

        this.volumeMapper = vtkVolumeMapper.newInstance();

        this.volume = vtkVolume.newInstance();
        this.volume.setMapper(this.volumeMapper);

        this.colorTransferFunction = vtkColorTransferFunction.newInstance();
        this._setupColorTransferFunction();

        this.opacityFunction = vtkPiecewiseFunction.newInstance();
        this._setupDefaultOpacity();

        const volumeProperty = this.volume.getProperty();

        volumeProperty.setRGBTransferFunction(0, this.colorTransferFunction);

        volumeProperty.setScalarOpacity(0, this.opacityFunction);

        volumeProperty.setInterpolationTypeToLinear();

        volumeProperty.setShade(true);

        volumeProperty.setAmbient(0.2);
        volumeProperty.setDiffuse(0.7);
        volumeProperty.setSpecular(0.3);

        volumeProperty.setScalarOpacityUnitDistance(0, 1.0);

        this._iniciarContadorFps();

        console.log('🔧 Pipeline de renderizado vtk.js inicializado');
    }

    _setupColorTransferFunction() {
        const ctf = this.colorTransferFunction;

        ctf.addRGBPoint(0, 0.0, 0.0, 0.0);
        ctf.addRGBPoint(20, 0.0, 0.0, 0.0);

        ctf.addRGBPoint(30, 0.3, 0.25, 0.1);
        ctf.addRGBPoint(70, 0.6, 0.5, 0.2);

        ctf.addRGBPoint(80, 0.7, 0.45, 0.4);
        ctf.addRGBPoint(140, 0.9, 0.65, 0.6);

        ctf.addRGBPoint(150, 0.95, 0.85, 0.8);
        ctf.addRGBPoint(200, 1.0, 1.0, 1.0);

        ctf.addRGBPoint(220, 0.0, 0.9, 1.0);
        ctf.addRGBPoint(255, 0.0, 1.0, 1.0);
    }

    _setupDefaultOpacity() {
        this.updateTransferFunction(0.0, 0.4, 0.9);
    }

    loadVolume(buffer, dimensions, spacing, origin) {
        this.dimensions = dimensions;
        this.spacing = spacing;
        this.origin = origin;

        this.imageData = vtkImageData.newInstance();
        this.imageData.setDimensions(dimensions);
        this.imageData.setSpacing(spacing);
        this.imageData.setOrigin(origin);

        const float32Data = new Float32Array(buffer);
        const dataArray = vtkDataArray.newInstance({
            name: 'Scalars',
            numberOfComponents: 1,
            values: float32Data,
        });

        this.imageData.getPointData().setScalars(dataArray);

        this.volumeMapper.setInputData(this.imageData);

        const avgSpacing = (spacing[0] + spacing[1] + spacing[2]) / 3.0;
        this.volume.getProperty().setScalarOpacityUnitDistance(0, avgSpacing);

        if (this.volumeLoaded) {
            this.renderer.removeVolume(this.volume);
        }
        this.renderer.addVolume(this.volume);
        this.volumeLoaded = true;

        this.resetCamera();

        console.log(`📦 Volumen cargado: ${dimensions.join('×')} vóxeles, ` +
            `espaciado: [${spacing.join(', ')}] mm`);
    }

    updateTransferFunction(fatOpacity, glandularOpacity, anomalyOpacity) {
        const ofun = this.opacityFunction;

        ofun.removeAllPoints();

        ofun.addPoint(0, 0.0);
        ofun.addPoint(20, 0.0);

        const fatScaled = fatOpacity * 0.3;
        ofun.addPoint(25, 0.0);
        ofun.addPoint(50, fatScaled);
        ofun.addPoint(75, fatScaled);

        const glandularScaled = glandularOpacity * 0.5;
        ofun.addPoint(80, glandularScaled * 0.5);
        ofun.addPoint(110, glandularScaled);
        ofun.addPoint(145, glandularScaled);

        const anomalyScaled = anomalyOpacity * 0.8;
        ofun.addPoint(150, anomalyScaled * 0.6);
        ofun.addPoint(180, anomalyScaled);
        ofun.addPoint(210, anomalyScaled);

        const calcScaled = anomalyOpacity * 1.0;
        ofun.addPoint(220, calcScaled);
        ofun.addPoint(255, calcScaled);

        this.render();
    }

    showBoundingBox(voxelCoords) {
        if (!this.dimensions || !this.spacing || !this.origin) {
            console.warn('⚠️ No se puede mostrar la bounding box sin un volumen cargado');
            return;
        }

        const [vxMin, vyMin, vzMin, vxMax, vyMax, vzMax] = voxelCoords;
        const worldXMin = this.origin[0] + vxMin * this.spacing[0];
        const worldYMin = this.origin[1] + vyMin * this.spacing[1];
        const worldZMin = this.origin[2] + vzMin * this.spacing[2];
        const worldXMax = this.origin[0] + vxMax * this.spacing[0];
        const worldYMax = this.origin[1] + vyMax * this.spacing[1];
        const worldZMax = this.origin[2] + vzMax * this.spacing[2];
        this.bboxVoxel = [vxMin, vyMin, vzMin, vxMax, vyMax, vzMax];
        this.bboxWorld = [worldXMin, worldYMin, worldZMin, worldXMax, worldYMax, worldZMax];

        if (this.bboxActor) {
            this.renderer.removeActor(this.bboxActor);
        }
        if (this.bboxGlowActor) {
            this.renderer.removeActor(this.bboxGlowActor);
        }

        this.bboxCubeSource = vtkCubeSource.newInstance();
        this.bboxCubeSource.setBounds(
            worldXMin, worldXMax,
            worldYMin, worldYMax,
            worldZMin, worldZMax
        );

        const bboxMapper = vtkMapper.newInstance();
        bboxMapper.setInputConnection(this.bboxCubeSource.getOutputPort());

        this.bboxActor = vtkActor.newInstance();
        this.bboxActor.setMapper(bboxMapper);

        const bboxProp = this.bboxActor.getProperty();
        bboxProp.setRepresentationToWireframe();
        bboxProp.setColor(1.0, 0.2, 0.3);
        bboxProp.setLineWidth(3);
        bboxProp.setOpacity(0.85);

        this.renderer.addActor(this.bboxActor);

        this.bboxGlowCubeSource = vtkCubeSource.newInstance();
        this.bboxGlowCubeSource.setBounds(
            worldXMin, worldXMax,
            worldYMin, worldYMax,
            worldZMin, worldZMax
        );

        const glowMapper = vtkMapper.newInstance();
        glowMapper.setInputConnection(this.bboxGlowCubeSource.getOutputPort());

        this.bboxGlowActor = vtkActor.newInstance();
        this.bboxGlowActor.setMapper(glowMapper);

        const glowProp = this.bboxGlowActor.getProperty();
        glowProp.setRepresentationToSurface();
        glowProp.setColor(0.0, 0.8, 1.0);
        glowProp.setOpacity(0.08);

        this.renderer.addActor(this.bboxGlowActor);

        this.render();

        console.log(`📦 Bounding Box mostrada: vóxel [${voxelCoords.join(', ')}] → ` +
            `mundo [${worldXMin.toFixed(1)}, ${worldYMin.toFixed(1)}, ${worldZMin.toFixed(1)}, ` +
            `${worldXMax.toFixed(1)}, ${worldYMax.toFixed(1)}, ${worldZMax.toFixed(1)}]`);
    }

    hideBoundingBox() {
        this.bboxVoxel = null;
        this.bboxWorld = null;

        if (this.bboxActor) {
            this.renderer.removeActor(this.bboxActor);
            this.bboxActor = null;
        }

        if (this.bboxGlowActor) {
            this.renderer.removeActor(this.bboxGlowActor);
            this.bboxGlowActor = null;
        }

        this.render();

        console.log('📦 Bounding Box ocultada');
    }

    getCameraData() {
        if (!this.renderer) return null;
        const camera = this.renderer.getActiveCamera();
        return {
            position: camera.getPosition(),
            focalPoint: camera.getFocalPoint(),
            viewAngle: camera.getViewAngle(),
            distance: camera.getDistance(),
        };
    }

    resetCamera() {
        this.renderer.resetCamera();
        this.renderWindow.render();
        console.log('📷 Cámara reiniciada');
    }

    resize() {
        if (this.genericRenderWindow) {
            this.genericRenderWindow.resize();
        }
    }

    render() {
        if (this.renderWindow) {
            this.renderWindow.render();
            if (this._contarEnRender) this._registrarFrame();
        }
    }
}