import os
import tempfile
import numpy as np
import pydicom
from pydicom.errors import InvalidDicomError
from scipy import ndimage

MAX_DIM_XY = 256
MAX_DIM_Z = 96


def _extraer_metadatos(dataset: pydicom.Dataset) -> tuple[dict, bool]:
    metadatos = {}

    filas = getattr(dataset, 'Rows', 0)
    columnas = getattr(dataset, 'Columns', 0)
    num_frames = int(getattr(dataset, 'NumberOfFrames', 1))
    metadatos['dimensions'] = [int(filas), int(columnas), num_frames]

    spacing_x = 1.0
    spacing_y = 1.0
    spacing_z = 1.0
    tiene_spacing_xy = False

    if hasattr(dataset, 'PixelSpacing') and dataset.PixelSpacing:
        spacing_y = float(dataset.PixelSpacing[0])
        spacing_x = float(dataset.PixelSpacing[1])
        tiene_spacing_xy = True
    elif hasattr(dataset, 'ImagerPixelSpacing') and dataset.ImagerPixelSpacing:
        spacing_y = float(dataset.ImagerPixelSpacing[0])
        spacing_x = float(dataset.ImagerPixelSpacing[1])
        tiene_spacing_xy = True

    if hasattr(dataset, 'SpacingBetweenSlices') and dataset.SpacingBetweenSlices:
        spacing_z = float(dataset.SpacingBetweenSlices)
    elif hasattr(dataset, 'SliceThickness') and dataset.SliceThickness:
        spacing_z = float(dataset.SliceThickness)

    shared = getattr(dataset, 'SharedFunctionalGroupsSequence', None)
    if shared and len(shared) > 0:
        pm = getattr(shared[0], 'PixelMeasuresSequence', None)
        if pm and len(pm) > 0:
            if not tiene_spacing_xy and hasattr(pm[0], 'PixelSpacing') and pm[0].PixelSpacing:
                spacing_y = float(pm[0].PixelSpacing[0])
                spacing_x = float(pm[0].PixelSpacing[1])
                tiene_spacing_xy = True
            if hasattr(pm[0], 'SpacingBetweenSlices') and pm[0].SpacingBetweenSlices:
                spacing_z = float(pm[0].SpacingBetweenSlices)
            elif hasattr(pm[0], 'SliceThickness') and pm[0].SliceThickness:
                spacing_z = float(pm[0].SliceThickness)

    metadatos['spacing'] = [spacing_x, spacing_y, spacing_z]

    if hasattr(dataset, 'ImagePositionPatient') and dataset.ImagePositionPatient:
        metadatos['origin'] = [
            float(dataset.ImagePositionPatient[0]),
            float(dataset.ImagePositionPatient[1]),
            float(dataset.ImagePositionPatient[2])
        ]
    else:
        metadatos['origin'] = [0.0, 0.0, 0.0]

    metadatos['patient_name'] = str(getattr(dataset, 'PatientName', 'Desconocido'))
    metadatos['modality'] = str(getattr(dataset, 'Modality', 'Desconocida'))
    metadatos['study_description'] = str(
        getattr(dataset, 'StudyDescription', 'Sin descripción')
    )

    return metadatos, tiene_spacing_xy


def _optimizar_volumen(
    volumen_raw: np.ndarray,
    metadatos: dict,
    dataset: pydicom.Dataset,
    tiene_spacing_xy: bool,
) -> tuple[np.ndarray, dict]:
    nx, ny, nz = volumen_raw.shape

    step_xy = max(1, int(np.ceil(max(nx, ny) / MAX_DIM_XY)))
    step_z = max(1, int(np.ceil(nz / MAX_DIM_Z)))

    if step_xy > 1 or step_z > 1:
        nx_out = nx // step_xy
        ny_out = ny // step_xy
        tx = nx_out * step_xy
        ty = ny_out * step_xy
        z_indices = range(0, nz, step_z)

        volumen = np.empty((nx_out, ny_out, len(z_indices)), dtype=np.float32)
        for idx, z in enumerate(z_indices):
            corte = volumen_raw[:tx, :ty, z].astype(np.float32)
            volumen[:, :, idx] = corte.reshape(nx_out, step_xy, ny_out, step_xy).mean(axis=(1, 3))
    else:
        volumen = volumen_raw.astype(np.float32, copy=True)

    metadatos['dimensions'] = [
        int(volumen.shape[0]),
        int(volumen.shape[1]),
        int(volumen.shape[2]),
    ]

    if nz > 1 and metadatos['spacing'][2] > 10.0:
        metadatos['spacing'][2] = round((metadatos['spacing'][2] / nz) * step_z, 3)
    elif tiene_spacing_xy:
        metadatos['spacing'][2] *= step_z

    if tiene_spacing_xy:
        metadatos['spacing'][0] *= step_xy
        metadatos['spacing'][1] *= step_xy

    if str(getattr(dataset, 'PhotometricInterpretation', '')) == 'MONOCHROME1':
        volumen = float(volumen.max()) - volumen

    val_max = float(volumen.max())
    if val_max > 255.0:
        mascara_fondo = volumen <= 0
        tejido = volumen[~mascara_fondo]
        if tejido.size > 0:
            p_low = float(np.percentile(tejido, 5))
            p_high = float(np.percentile(tejido, 99.5))
            if p_high > p_low:
                norm = np.clip((volumen - p_low) / (p_high - p_low), 0.0, 1.0)
                volumen = 35.0 + norm * 175.0
                volumen[mascara_fondo] = 0.0
            else:
                volumen = (volumen / val_max) * 210.0

        volumen = ndimage.gaussian_filter(volumen, sigma=(1.0, 1.0, 0.5))
        volumen[mascara_fondo] = 0.0

    return volumen, metadatos


def load_dicom_series(directory_path: str) -> tuple[np.ndarray, dict]:
    if not os.path.isdir(directory_path):
        raise FileNotFoundError(
            f"Error: El directorio no existe: {directory_path}"
        )

    datasets = []
    for nombre_archivo in os.listdir(directory_path):
        ruta_archivo = os.path.join(directory_path, nombre_archivo)
        if not os.path.isfile(ruta_archivo):
            continue

        try:
            ds = pydicom.dcmread(ruta_archivo, force=True)
            if hasattr(ds, 'pixel_array'):
                datasets.append(ds)
        except (InvalidDicomError, Exception):
            continue

    if not datasets:
        raise ValueError(
            f"Error: No se encontraron archivos DICOM válidos en: {directory_path}"
        )

    try:
        datasets.sort(key=lambda ds: int(getattr(ds, 'InstanceNumber', 0)))
    except (TypeError, ValueError):
        try:
            datasets.sort(key=lambda ds: float(getattr(ds, 'SliceLocation', 0.0)))
        except (TypeError, ValueError):
            pass

    slices = []
    for ds in datasets:
        try:
            slices.append(ds.pixel_array)
        except Exception as e:
            print(f"  Advertencia: No se pudo leer un corte: {e}")
            continue

    if not slices:
        raise ValueError(
            "Error: No se pudieron extraer datos de píxeles de los archivos DICOM."
        )

    volumen_raw = np.stack(slices, axis=-1)
    metadatos, tiene_spacing_xy = _extraer_metadatos(datasets[0])

    if len(datasets) > 1:
        try:
            pos1 = float(getattr(datasets[0], 'SliceLocation', 0.0))
            pos2 = float(getattr(datasets[1], 'SliceLocation', 0.0))
            spacing_z = abs(pos2 - pos1)
            if spacing_z > 0:
                metadatos['spacing'][2] = spacing_z
        except (TypeError, ValueError):
            pass

    return _optimizar_volumen(volumen_raw, metadatos, datasets[0], tiene_spacing_xy)


def load_dicom_file(file_path: str) -> tuple[np.ndarray, dict]:
    if not os.path.isfile(file_path):
        raise FileNotFoundError(
            f"Error: El archivo no existe: {file_path}"
        )

    try:
        dataset = pydicom.dcmread(file_path, force=True)
    except InvalidDicomError:
        raise ValueError(
            f"Error: El archivo no es un DICOM válido: {file_path}"
        )

    if not hasattr(dataset, 'pixel_array'):
        raise ValueError(
            f"Error: El archivo DICOM no contiene datos de píxeles: {file_path}"
        )

    pixel_data = dataset.pixel_array

    if pixel_data.ndim == 2:
        volumen_raw = pixel_data[:, :, np.newaxis]
    elif pixel_data.ndim == 3:
        num_frames = int(getattr(dataset, 'NumberOfFrames', pixel_data.shape[0]))
        if pixel_data.shape[0] == num_frames:
            volumen_raw = np.transpose(pixel_data, (1, 2, 0))
        else:
            volumen_raw = pixel_data
    elif pixel_data.ndim == 4:
        pixel_gris = np.mean(pixel_data, axis=-1)
        volumen_raw = np.transpose(pixel_gris, (1, 2, 0))
    else:
        raise ValueError(
            f"Error: Dimensionalidad no soportada: {pixel_data.ndim}D"
        )

    metadatos, tiene_spacing_xy = _extraer_metadatos(dataset)
    return _optimizar_volumen(volumen_raw, metadatos, dataset, tiene_spacing_xy)


def process_uploaded_dicom(file_bytes: bytes, filename: str) -> tuple[np.ndarray, dict]:
    archivo_temp = None

    try:
        _, extension = os.path.splitext(filename)
        if not extension:
            extension = '.dcm'

        archivo_temp = tempfile.NamedTemporaryFile(
            suffix=extension,
            delete=False,
            prefix='mastograf3d_'
        )
        archivo_temp.write(file_bytes)
        archivo_temp.close()

        volumen, metadatos = load_dicom_file(archivo_temp.name)
        metadatos['original_filename'] = filename

        return volumen, metadatos

    except (InvalidDicomError, Exception) as e:
        raise ValueError(
            f"Error al procesar el archivo DICOM '{filename}': {str(e)}"
        )

    finally:
        if archivo_temp and os.path.exists(archivo_temp.name):
            try:
                os.unlink(archivo_temp.name)
            except OSError:
                pass