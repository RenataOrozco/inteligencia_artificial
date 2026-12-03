import java.util.Random;

public class ocho_reinas {

    private static final int N = 8;
    private static int contadorSoluciones = 0;

    public static void main(String[] args) {
        // tablero[i] almacena la columna en la que está la reina de la fila i
        int[] tablero = new int[N];
        
        System.out.println("Buscando soluciones con Búsqueda en Profundidad (DFS)...\n");
        // Iniciar la búsqueda recursiva DFS desde la fila 0
        buscarDFS(tablero, 0);
        
        System.out.println("Total de soluciones encontradas: " + contadorSoluciones);
    }

    /**
     * Algoritmo recursivo DFS para colocar reinas fila por fila.
     */
    private static void buscarDFS(int[] tablero, int fila) {
        // CASO BASE: Si llegamos a la fila N, encontramos una solución completa
        if (fila == N) {
            contadorSoluciones++;
            mostrarSolucion(tablero);
            return;
        }

        // PASO RECURSIVO: Explorar cada columna de la fila actual
        for (int col = 0; col < N; col++) {
            if (esPosicionValida(tablero, fila, col)) {
                tablero[fila] = col;          // Colocar la reina en (fila, col)
                buscarDFS(tablero, fila + 1); // Profundizar a la siguiente fila
                // Al regresar de la llamada recursiva ocurre el Backtracking implícito
            }
        }
    }

    /**
     * Verifica si es seguro colocar una reina en la posición (fila, col).
     */
    private static boolean esPosicionValida(int[] tablero, int filaActual, int colActual) {
        for (int i = 0; i < filaActual; i++) {
            int colAnterior = tablero[i];

            // 1. Misma columna
            if (colAnterior == colActual) {
                return false;
            }

            // 2. Mismas diagonales (la diferencia de filas equivale a la de columnas)
            if (Math.abs(i - filaActual) == Math.abs(colAnterior - colActual)) {
                return false;
            }
        }
        return true;
    }

    /**
     * Imprime el tablero de la solución formateado.
     */
    private static void mostrarSolucion(int[] tablero) {
        System.out.println("--- Solución " + contadorSoluciones + " ---");
        for (int i = 0; i < N; i++) {
            for (int j = 0; j < N; j++) {
                if (tablero[i] == j) {
                    System.out.print(" Q ");
                } else {
                    System.out.print(" . ");
                }
            }
            System.out.println();
        }
        System.out.println();
    }
}