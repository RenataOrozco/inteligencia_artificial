from abc import ABC, abstractmethod
import numpy as np
from scipy import ndimage


class BreastLesionDetector(ABC):

    @abstractmethod
    def detect(self, volume: np.ndarray, spacing: tuple) -> dict:
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        pass


class HeuristicDensityDetector(BreastLesionDetector):

    CONTRASTE_REFERENCIA = 1.0
    CONFIANZA_MAXIMA = 0.95

    def __init__(self, threshold: float = 150.0, margin: int = 3,
                 calc_threshold: float = 220.0, calc_distance: float = 15.0):
        self._threshold = threshold
        self._margin = margin
        self._calc_threshold = calc_threshold
        self._calc_distance = calc_distance

    @property
    def model_name(self) -> str:
        return "HeuristicDensityDetector (Detector heurístico - NO es IA)"

    @staticmethod
    def _resultado_vacio(modelo: str, **extra) -> dict:
        return {
            "coordinates": [0, 0, 0, 0, 0, 0],
            "confidence": 0.0,
            "model": modelo,
            "has_anomaly": False,
            "status": "Sin anomalías detectadas",
            **extra,
        }

    def detect(self, volume: np.ndarray, spacing: tuple = (1.0, 1.0, 1.0)) -> dict:
        if volume is None or volume.size == 0:
            return self._resultado_vacio(self.model_name)

        vol = volume.astype(np.float32)
        dim = vol.shape

        umbral = self._threshold
        mascara = vol >= umbral
        if not mascara.any():
            tejido = vol[vol > 0]
            if tejido.size == 0:
                return self._resultado_vacio(self.model_name)
            umbral = float(np.percentile(tejido, 99))
            mascara = vol >= umbral
            if not mascara.any():
                return self._resultado_vacio(self.model_name)

        estructura = ndimage.generate_binary_structure(3, 3)
        etiquetas, n = ndimage.label(mascara, structure=estructura)
        indices = range(1, n + 1)
        volumenes = np.asarray(ndimage.sum(mascara, etiquetas, indices))

        principal = int(np.argmax(volumenes)) + 1
        objetos = ndimage.find_objects(etiquetas)
        caja = [(s.start, s.stop - 1) for s in objetos[principal - 1]]

        incluidas = 0
        for k in indices:
            if k == principal:
                continue
            if float(vol[etiquetas == k].mean()) < self._calc_threshold:
                continue
            centro = ndimage.center_of_mass(mascara, etiquetas, k)
            distancia = float(np.sqrt(sum(
                max(caja[e][0] - centro[e], 0.0, centro[e] - caja[e][1]) ** 2
                for e in range(3)
            )))
            if distancia <= self._calc_distance:
                obj = objetos[k - 1]
                caja = [(min(caja[e][0], obj[e].start), max(caja[e][1], obj[e].stop - 1))
                        for e in range(3)]
                incluidas += 1

        m = self._margin
        minimo = [max(0, caja[e][0] - m) for e in range(3)]
        maximo = [min(dim[e] - 1, caja[e][1] + m) for e in range(3)]

        en_principal = etiquetas == principal
        media_componente = float(vol[en_principal].mean())
        glandular = vol[(vol >= 80) & (vol < umbral)]
        if glandular.size == 0:
            glandular = vol[(vol > 0) & ~mascara]
        referencia = float(np.median(glandular)) if glandular.size else 0.0

        if referencia > 0:
            contraste = media_componente / referencia - 1.0
            contraste_norm = max(0.0, min(1.0, contraste / self.CONTRASTE_REFERENCIA))
        else:
            contraste, contraste_norm = 0.0, 0.0

        factor_tamano = min(1.0, float(volumenes[principal - 1]) / 50.0)
        confianza = min(self.CONFIANZA_MAXIMA, contraste_norm * factor_tamano)

        return {
            "coordinates": [int(minimo[0]), int(minimo[1]), int(minimo[2]),
                            int(maximo[0]), int(maximo[1]), int(maximo[2])],
            "confidence": round(float(confianza), 4),
            "model": self.model_name,
            "has_anomaly": True,
            "status": "Región sospechosa detectada — requiere valoración médica",
            "details": {
                "threshold": round(float(umbral), 2),
                "component_voxels": int(volumenes[principal - 1]),
                "component_mean_density": round(media_componente, 2),
                "glandular_reference_density": round(referencia, 2),
                "contrast": round(float(contraste), 4),
                "calcifications_included": incluidas,
                "confidence_note": "Estimación heurística (contraste de densidad), no una probabilidad.",
            },
        }


class MonaiModelDetector(BreastLesionDetector):

    def __init__(self, model_path: str = "best_model_clinical.pth", margin: int = 3):
        import os
        import torch
        from monai.networks.nets import UNet

        self._margin = margin
        self._torch = torch
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        if not os.path.isabs(model_path):
            base_dir = os.path.dirname(os.path.abspath(__file__))
            model_path = os.path.join(base_dir, model_path)
        self._model_path = model_path

        if not os.path.isfile(self._model_path):
            raise FileNotFoundError(
                f"No se encontró el archivo de pesos: {self._model_path}"
            )

        self._model = UNet(
            spatial_dims=3,
            in_channels=1,
            out_channels=1,
            channels=(16, 32, 64, 128, 256),
            strides=(2, 2, 2, 2),
            num_res_units=2,
        ).to(self._device)

        try:
            checkpoint = torch.load(
                self._model_path, map_location=self._device, weights_only=True
            )
        except TypeError:
            checkpoint = torch.load(self._model_path, map_location=self._device)

        state_dict = (
            checkpoint["state_dict"]
            if isinstance(checkpoint, dict) and "state_dict" in checkpoint
            else checkpoint
        )
        self._model.load_state_dict(state_dict)
        self._model.eval()
        self.is_loaded = True
        print(f"  [IA] Modelo MONAI 3D U-Net cargado en {self._device}: {self._model_path}")

    @property
    def model_name(self) -> str:
        return "MONAI 3D U-Net (IA)"

    def detect(self, volume: np.ndarray, spacing: tuple = (1.0, 1.0, 1.0)) -> dict:
        if volume is None or volume.size == 0:
            return HeuristicDensityDetector._resultado_vacio(self.model_name)

        original_shape = volume.shape
        vol = volume.astype(np.float32)

        v_min, v_max = float(vol.min()), float(vol.max())
        if v_max > v_min:
            vol = (vol - v_min) / (v_max - v_min)

        zoom_in = (
            128.0 / original_shape[0],
            128.0 / original_shape[1],
            64.0 / original_shape[2],
        )
        vol_resized = ndimage.zoom(vol, zoom_in, order=1)

        vol_tensor = (
            self._torch.from_numpy(vol_resized)
            .unsqueeze(0)
            .unsqueeze(0)
            .to(self._device)
        )
        with self._torch.no_grad():
            output = self._model(vol_tensor)
            prob_mask_resized = (
                self._torch.sigmoid(output).squeeze().cpu().numpy()
            )

        zoom_out = (
            original_shape[0] / prob_mask_resized.shape[0],
            original_shape[1] / prob_mask_resized.shape[1],
            original_shape[2] / prob_mask_resized.shape[2],
        )
        prob_mask = ndimage.zoom(prob_mask_resized, zoom_out, order=1)

        binary_mask = prob_mask > 0.5
        estructura = ndimage.generate_binary_structure(3, 3)
        labeled_mask, num_features = ndimage.label(binary_mask, structure=estructura)

        if num_features == 0:
            return HeuristicDensityDetector._resultado_vacio(
                self.model_name,
                details={
                    "component_voxels": 0,
                    "component_mean_density": 0.0,
                    "confidence_note": "No se detectaron regiones con probabilidad > 50%.",
                },
            )

        indices = range(1, num_features + 1)
        volumenes = np.asarray(ndimage.sum(binary_mask, labeled_mask, indices))
        principal = int(np.argmax(volumenes)) + 1
        objetos = ndimage.find_objects(labeled_mask)
        obj = objetos[principal - 1]

        m = self._margin
        xmin = max(0, obj[0].start - m)
        ymin = max(0, obj[1].start - m)
        zmin = max(0, obj[2].start - m)
        xmax = min(original_shape[0] - 1, obj[0].stop - 1 + m)
        ymax = min(original_shape[1] - 1, obj[1].stop - 1 + m)
        zmax = min(original_shape[2] - 1, obj[2].stop - 1 + m)

        en_principal = labeled_mask == principal
        confianza = float(prob_mask[en_principal].mean())

        return {
            "coordinates": [int(xmin), int(ymin), int(zmin), int(xmax), int(ymax), int(zmax)],
            "confidence": round(confianza, 4),
            "model": self.model_name,
            "has_anomaly": True,
            "status": "Región sospechosa detectada — requiere valoración médica",
            "details": {
                "threshold": 0.5,
                "component_voxels": int(volumenes[principal - 1]),
                "component_mean_density": round(float(volume[en_principal].mean()), 2),
                "glandular_reference_density": 0.0,
                "contrast": 0.0,
                "calcifications_included": 0,
                "confidence_note": "Probabilidad media de la máscara 3D U-Net (no calibrada clínicamente).",
            },
        }


def get_detector() -> BreastLesionDetector:
    try:
        return MonaiModelDetector(model_path="best_model_clinical.pth", margin=3)
        #return HeuristicDensityDetector()
    except Exception as e:
        print(f"  [Aviso] No se pudo activar MonaiModelDetector ({e}). Usando detector heurístico.")
        return HeuristicDensityDetector()


def caja_real_fantoma(metadatos: dict):
    ubicacion = (metadatos or {}).get("anomaly_location")
    if not ubicacion:
        return None
    centro = ubicacion["mass_center"]
    radio = float(ubicacion["mass_radius"])
    sigma = radio / 2.0
    radio_efectivo = min(1.5 * radio, sigma * float(np.sqrt(2.0 * np.log(200.0 / 10.0))))
    r = int(np.floor(radio_efectivo))
    caja = [int(c) - r for c in centro] + [int(c) + r for c in centro]
    return caja, ubicacion.get("calcifications_center")


def comparar_con_fantoma(coordenadas: list, metadatos: dict):
    real = caja_real_fantoma(metadatos)
    if real is None:
        return None
    caja_real, centro_calc = real
    det = [float(c) for c in coordenadas]

    inter = 1.0
    for e in range(3):
        lado = min(det[e + 3], caja_real[e + 3]) - max(det[e], caja_real[e]) + 1
        inter *= max(0.0, lado)
    vol_det = np.prod([det[e + 3] - det[e] + 1 for e in range(3)])
    vol_real = np.prod([caja_real[e + 3] - caja_real[e] + 1 for e in range(3)])
    iou = float(inter / (vol_det + vol_real - inter))

    c_det = np.array([(det[e] + det[e + 3]) / 2.0 for e in range(3)])
    c_real = np.array([(caja_real[e] + caja_real[e + 3]) / 2.0 for e in range(3)])

    def dentro(p):
        return p is not None and all(det[e] <= p[e] <= det[e + 3] for e in range(3))

    return {
        "iou": round(iou, 4),
        "center_distance_voxels": round(float(np.linalg.norm(c_det - c_real)), 2),
        "contains_mass_center": dentro(metadatos["anomaly_location"]["mass_center"]),
        "contains_calcifications_center": dentro(centro_calc),
        "true_box": caja_real,
    }


def imprimir_verificacion(resultado: dict, metadatos: dict) -> None:
    comp = comparar_con_fantoma(resultado["coordinates"], metadatos)
    if comp is None:
        return
    print("  [Verificación vs fantoma]")
    print(f"    Caja detectada: {resultado['coordinates']}")
    print(f"    Caja real:      {comp['true_box']}")
    print(f"    IoU: {comp['iou']:.3f}  |  distancia entre centros: {comp['center_distance_voxels']:.2f} vóxeles")
    print(f"    Contiene el centro de la masa: {comp['contains_mass_center']}  |  "
          f"de las calcificaciones: {comp['contains_calcifications_center']}")


if __name__ == "__main__":
    import json
    import os
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    volumen = np.load(os.path.join(base, "phantom.npy")).astype(np.float32)
    with open(os.path.join(base, "phantom_meta.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    res = get_detector().detect(volumen, tuple(meta["spacing"]))
    print(f"Detector: {res['model']}")
    print(f"Confianza (estimación): {res['confidence']}  Detalles: {res['details']}")
    imprimir_verificacion(res, meta)