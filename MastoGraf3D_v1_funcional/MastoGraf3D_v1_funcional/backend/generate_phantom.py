

import os
import json
import numpy as np


def crear_forma_mama(vol_shape: tuple, centro: tuple, semi_ejes: tuple) -> np.ndarray:
    """Crea una máscara semi-elipsoide que representa la forma de la mama.

    Args:
        vol_shape: Dimensiones del volumen (x, y, z).
        centro: Centro del elipsoide (cx, cy, cz).
        semi_ejes: Semi-ejes del elipsoide (ax, ay, az).

    Returns:
        Arreglo numpy 3D con valores de 0.0 a 1.0 (máscara suave).
    """
    # Crear coordenadas para cada eje
    x = np.arange(vol_shape[0])
    y = np.arange(vol_shape[1])
    z = np.arange(vol_shape[2])

    # Crear malla 3D de coordenadas
    X, Y, Z = np.meshgrid(x, y, z, indexing='ij')

    # Calcular distancia normalizada al centro del elipsoide
    # La ecuación del elipsoide es: (x/a)^2 + (y/b)^2 + (z/c)^2 = 1
    distancia = ((X - centro[0]) / semi_ejes[0]) ** 2 + \
                ((Y - centro[1]) / semi_ejes[1]) ** 2 + \
                ((Z - centro[2]) / semi_ejes[2]) ** 2

    # Crear máscara suave con caída gradual en el borde
    # Usamos una función sigmoide invertida para suavizar la transición
    # El factor 20 controla la suavidad del borde
    mascara = 1.0 / (1.0 + np.exp(20 * (distancia - 1.0)))

    return mascara


def generar_tejido_graso(vol_shape: tuple, rng: np.random.Generator) -> np.ndarray:
    """Genera ruido que simula tejido graso (valores 30-70).

    Args:
        vol_shape: Dimensiones del volumen.
        rng: Generador de números aleatorios de numpy.

    Returns:
        Arreglo numpy 3D con valores de tejido graso.
    """
    # Generar ruido uniforme en el rango de tejido graso
    grasa = rng.uniform(30.0, 70.0, size=vol_shape).astype(np.float32)
    return grasa


def generar_tejido_glandular(vol_shape: tuple, mascara_mama: np.ndarray,
                              rng: np.random.Generator,
                              num_blobs: int = 25) -> np.ndarray:
    """Genera regiones irregulares de tejido glandular usando gaussianas.

    Crea múltiples 'blobs' gaussianos dispersos dentro de la mama para
    simular tejido glandular denso (valores 80-140). Aproximadamente
    30-40% del interior de la mama será glandular.

    Args:
        vol_shape: Dimensiones del volumen.
        mascara_mama: Máscara binaria/suave de la forma de la mama.
        rng: Generador de números aleatorios.
        num_blobs: Número de blobs gaussianos a generar.

    Returns:
        Arreglo numpy 3D con valores de tejido glandular.
    """
    glandular = np.zeros(vol_shape, dtype=np.float32)

    # Crear coordenadas para la malla 3D
    x = np.arange(vol_shape[0])
    y = np.arange(vol_shape[1])
    z = np.arange(vol_shape[2])
    X, Y, Z = np.meshgrid(x, y, z, indexing='ij')

    for _ in range(num_blobs):
        # Posición aleatoria dentro de la región de la mama
        # Centramos los blobs cerca del centro de la mama con dispersión
        cx = rng.normal(64, 15)
        cy = rng.normal(64, 15)
        cz = rng.normal(32, 8)

        # Tamaño aleatorio del blob (sigma de la gaussiana)
        sigma_x = rng.uniform(5, 15)
        sigma_y = rng.uniform(5, 15)
        sigma_z = rng.uniform(3, 8)

        # Intensidad aleatoria del blob
        intensidad = rng.uniform(80, 140)

        # Calcular la gaussiana 3D
        gaussiana = intensidad * np.exp(
            -((X - cx) ** 2 / (2 * sigma_x ** 2) +
              (Y - cy) ** 2 / (2 * sigma_y ** 2) +
              (Z - cz) ** 2 / (2 * sigma_z ** 2))
        )

        # Acumular las contribuciones de cada blob
        glandular += gaussiana

    # Normalizar al rango glandular (80-140) donde hay tejido significativo
    max_val = glandular.max()
    if max_val > 0:
        glandular = (glandular / max_val) * 140.0

    # Aplicar un umbral para que solo ~30-40% del interior sea glandular
    umbral = np.percentile(glandular[mascara_mama > 0.5], 60)
    glandular[glandular < umbral] = 0

    # Re-escalar las regiones glandulares al rango 80-140
    mascara_gland = glandular > 0
    if mascara_gland.any():
        min_g = glandular[mascara_gland].min()
        max_g = glandular[mascara_gland].max()
        if max_g > min_g:
            glandular[mascara_gland] = 80 + (glandular[mascara_gland] - min_g) / (max_g - min_g) * 60

    return glandular


def generar_masa_densa(vol_shape: tuple, centro: tuple, radio: float) -> np.ndarray:
    """Genera una masa densa esférica con perfil gaussiano suave.

    Simula una lesión mamaria (masa densa) con valores 160-200.

    Args:
        vol_shape: Dimensiones del volumen.
        centro: Posición central de la masa (x, y, z).
        radio: Radio de la masa en vóxeles.

    Returns:
        Arreglo numpy 3D con la masa densa.
    """
    x = np.arange(vol_shape[0])
    y = np.arange(vol_shape[1])
    z = np.arange(vol_shape[2])
    X, Y, Z = np.meshgrid(x, y, z, indexing='ij')

    # Calcular distancia al centro de la masa
    distancia = np.sqrt(
        (X - centro[0]) ** 2 +
        (Y - centro[1]) ** 2 +
        (Z - centro[2]) ** 2
    )

    # Crear perfil gaussiano suave: máximo en el centro, decae con la distancia
    # sigma = radio/2 para que la masa sea visible pero con bordes suaves
    sigma = radio / 2.0
    masa = 200.0 * np.exp(-(distancia ** 2) / (2 * sigma ** 2))

    # Limitar a la región dentro del radio (con un poco de margen)
    masa[distancia > radio * 1.5] = 0

    # Asegurar que los valores estén en el rango 160-200 donde hay masa
    mascara_masa = masa > 10  # Umbral mínimo para considerar como masa
    if mascara_masa.any():
        # Escalar al rango 160-200
        masa[mascara_masa] = np.clip(masa[mascara_masa], 160, 200)

    # Los valores fuera de la masa quedan en 0
    masa[~mascara_masa] = 0

    return masa


def generar_microcalcificaciones(vol_shape: tuple, centro: tuple,
                                  radio_dispersion: int,
                                  rng: np.random.Generator,
                                  num_puntos: int = 6) -> np.ndarray:
    """Genera un cluster de microcalcificaciones (puntos muy brillantes).

    Las microcalcificaciones son puntos pequeños (1-2 vóxeles) con valores
    muy altos (230-255), agrupados en un área pequeña.

    Args:
        vol_shape: Dimensiones del volumen.
        centro: Centro del cluster de calcificaciones.
        radio_dispersion: Radio de dispersión del cluster en vóxeles.
        rng: Generador de números aleatorios.
        num_puntos: Número de microcalcificaciones (5-8).

    Returns:
        Arreglo numpy 3D con las microcalcificaciones.
    """
    calcificaciones = np.zeros(vol_shape, dtype=np.float32)

    for _ in range(num_puntos):
        # Posición aleatoria dentro del radio de dispersión
        dx = rng.integers(-radio_dispersion, radio_dispersion + 1)
        dy = rng.integers(-radio_dispersion, radio_dispersion + 1)
        dz = rng.integers(-radio_dispersion // 2, radio_dispersion // 2 + 1)

        px = int(np.clip(centro[0] + dx, 0, vol_shape[0] - 1))
        py = int(np.clip(centro[1] + dy, 0, vol_shape[1] - 1))
        pz = int(np.clip(centro[2] + dz, 0, vol_shape[2] - 1))

        # Intensidad aleatoria en el rango de calcificaciones
        intensidad = rng.uniform(230, 255)

        # Colocar el punto brillante (1-2 vóxeles)
        calcificaciones[px, py, pz] = intensidad

        # Agregar un vóxel adyacente aleatorio para hacer puntos de 1-2 vóxeles
        if rng.random() > 0.4:
            # Desplazamiento aleatorio de 1 vóxel en alguna dirección
            eje = rng.integers(0, 3)
            direccion = rng.choice([-1, 1])
            vecino = [px, py, pz]
            vecino[eje] = int(np.clip(vecino[eje] + direccion, 0, vol_shape[eje] - 1))
            calcificaciones[vecino[0], vecino[1], vecino[2]] = rng.uniform(230, 255)

    return calcificaciones


def generar_fantoma():
    """Función principal que genera el fantoma completo y lo guarda en disco.

    Genera un volumen 3D de 128x128x64 con tejidos simulados de mama,
    incluyendo una masa densa y microcalcificaciones como anomalías.
    """
    print("=" * 60)
    print("  MastoGraf3D - Generador de Fantoma Sintético de Mama")
    print("=" * 60)

    # --- Parámetros del volumen ---
    vol_shape = (128, 128, 64)       # Dimensiones: x, y, z
    spacing = (0.5, 0.5, 1.0)       # Espaciado físico en mm
    origin = (0.0, 0.0, 0.0)        # Origen del volumen

    # Parámetros de la forma de la mama
    centro_mama = (64, 64, 32)       # Centro del semi-elipsoide
    semi_ejes = (50, 55, 28)        # Semi-ejes del elipsoide

    # Parámetros de la masa densa (lesión principal)
    centro_masa = (80, 75, 35)       # Posición de la masa
    radio_masa = 8                   # Radio en vóxeles

    # Parámetros de microcalcificaciones
    centro_calcif = (85, 80, 37)     # Centro del cluster
    radio_dispersion = 6             # Radio de dispersión

    # Generador de números aleatorios con semilla fija para reproducibilidad
    rng = np.random.default_rng(seed=42)

    # --- 1. Crear la forma de la mama ---
    print("\n[1/6] Generando forma de mama (semi-elipsoide)...")
    mascara_mama = crear_forma_mama(vol_shape, centro_mama, semi_ejes)
    print(f"       Forma de mama creada. Vóxeles internos: {int((mascara_mama > 0.5).sum())}")

    # --- 2. Generar tejido graso como base ---
    print("[2/6] Generando tejido graso (rango 30-70)...")
    grasa = generar_tejido_graso(vol_shape, rng)

    # --- 3. Generar tejido glandular ---
    print("[3/6] Generando tejido glandular (rango 80-140)...")
    glandular = generar_tejido_glandular(vol_shape, mascara_mama, rng)
    # Calcular porcentaje de tejido glandular dentro de la mama
    interior_mama = mascara_mama > 0.5
    pct_glandular = (glandular[interior_mama] > 0).sum() / interior_mama.sum() * 100
    print(f"       Tejido glandular: {pct_glandular:.1f}% del interior de la mama")

    # --- 4. Generar masa densa (lesión) ---
    print("[4/6] Generando masa densa en posición ({}, {}, {})...".format(*centro_masa))
    masa = generar_masa_densa(vol_shape, centro_masa, radio_masa)
    print(f"       Vóxeles de masa densa: {int((masa > 0).sum())}")

    # --- 5. Generar microcalcificaciones ---
    print("[5/6] Generando microcalcificaciones cerca de ({}, {}, {})...".format(*centro_calcif))
    calcificaciones = generar_microcalcificaciones(
        vol_shape, centro_calcif, radio_dispersion, rng, num_puntos=6
    )
    print(f"       Puntos de calcificación: {int((calcificaciones > 0).sum())}")

    # --- 6. Componer el volumen final ---
    print("[6/6] Componiendo volumen final...")

    # Inicializar con aire (valor 0)
    volumen = np.zeros(vol_shape, dtype=np.float32)

    # Capa 1: Tejido graso dentro de la mama
    volumen = grasa * mascara_mama

    # Capa 2: Superponer tejido glandular (reemplaza donde es más denso)
    mascara_gland = glandular > 0
    volumen[mascara_gland] = np.maximum(volumen[mascara_gland], glandular[mascara_gland])

    # Capa 3: Superponer masa densa (reemplaza donde hay masa)
    mascara_masa_bool = masa > 0
    volumen[mascara_masa_bool] = masa[mascara_masa_bool]

    # Capa 4: Superponer microcalcificaciones (valor más alto siempre gana)
    mascara_calcif = calcificaciones > 0
    volumen[mascara_calcif] = calcificaciones[mascara_calcif]

    # Asegurar que todo fuera de la mama sea aire (valor ~0)
    volumen[mascara_mama < 0.1] = 0

    # Limitar valores al rango válido
    volumen = np.clip(volumen, 0.0, 255.0).astype(np.float32)

    # --- Guardar archivos ---
    # Crear directorio de datos si no existe
    directorio_datos = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(directorio_datos, exist_ok=True)

    # Guardar volumen como archivo numpy
    ruta_volumen = os.path.join(directorio_datos, "phantom.npy")
    np.save(ruta_volumen, volumen)
    print(f"\n✓ Volumen guardado en: {ruta_volumen}")
    print(f"  Dimensiones: {volumen.shape}")
    print(f"  Tipo de dato: {volumen.dtype}")
    print(f"  Rango de valores: [{volumen.min():.1f}, {volumen.max():.1f}]")
    print(f"  Tamaño en disco: {os.path.getsize(ruta_volumen) / 1024:.1f} KB")

    # Guardar metadatos como JSON
    metadatos = {
        "dimensions": list(vol_shape),
        "spacing": list(spacing),
        "origin": list(origin),
        "description": "Fantoma sintetico de mama para pruebas de MastoGraf3D",
        "tissue_ranges": {
            "air": [0, 10],
            "fat": [30, 70],
            "glandular": [80, 140],
            "mass": [160, 200],
            "calcifications": [230, 255]
        },
        "anomaly_location": {
            "mass_center": list(centro_masa),
            "mass_radius": radio_masa,
            "calcifications_center": list(centro_calcif)
        }
    }

    ruta_meta = os.path.join(directorio_datos, "phantom_meta.json")
    with open(ruta_meta, 'w', encoding='utf-8') as f:
        json.dump(metadatos, f, indent=2, ensure_ascii=False)
    print(f"✓ Metadatos guardados en: {ruta_meta}")

    print("\n" + "=" * 60)
    print("  Fantoma generado exitosamente.")
    print("=" * 60)


# --- Punto de entrada del script ---
if __name__ == "__main__":
    generar_fantoma()
