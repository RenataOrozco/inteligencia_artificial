import java.util.Random;


public class salto_caballo {
private static int N = 5;
private static int num_casillas = N * N;
private static int[] mov_fila = { 1, 2, 2, 1, -1, -2, -2, -1};
private static int[] mov_col = {-2, -1, 1, 2, 2, 1, -1, -2};



public static void main(String[] args) {

    int[][] tablero = new int[N][N];

    int[][] reglas = new int[N][N];



    Random rand = new Random(); // Inicio aleatorio

    int filaInicio = rand.nextInt(N);

    int colInicio = rand.nextInt(N);

// System.out.println("Posición inicial: (" + filaInicio + ", " + colInicio + ")\n");

    tablero[filaInicio][colInicio] = 1;
    reglas[filaInicio][colInicio] = 0;

    if (buscarDFS(tablero, reglas, filaInicio, colInicio, 1)) {
        System.out.println("Recorrido completado");
        mostrarTablero(tablero, reglas);
    } else {
    System.out.println("No existe un recorrido");
    }
}

private static boolean buscarDFS(int[][] tablero, int[][] reglas, int filaActual, int colActual, int saltoActual) {

    if (saltoActual == num_casillas) {
    return true;
    }

for (int i = 0; i < 8; i++) {
    int nuevaFila = filaActual + mov_fila[i]; // Recorrido de filas
    int nuevaCol = colActual + mov_col[i]; // Recorrido de columnas

    if (movimientoValido(tablero, nuevaFila, nuevaCol)) {
        tablero[nuevaFila][nuevaCol] = saltoActual + 1; // Registrar movimiento
        reglas[nuevaFila][nuevaCol] = i + 1; // Registra la regla que se usó

        if (buscarDFS(tablero, reglas, nuevaFila, nuevaCol, saltoActual + 1)) { // Recursividad
            return true; // Solución encontrada, propagar éxito hacia arriba
        }
        tablero[nuevaFila][nuevaCol] = 0; // Deshacer movimiento si el camino no llevó a solución
        reglas[nuevaFila][nuevaCol] = 0; // Limpia la matriz si el camino no llevó a solución
    }
}
return false; // Ninguna de las 8 reglas llevó a una solución desde este estado
}

private static boolean movimientoValido(int[][] tablero, int fila, int col) { // Verifica si la posición está dentro del tablero y no ha sido visitada.
    return (fila >= 0 && fila < N && col >= 0 && col < N && tablero[fila][col] == 0);

}

private static void mostrarTablero(int[][] tablero, int[][] reglas) {
    for (int i = 0; i < N; i++) {
        for (int j = 0; j < N; j++) {
            if (reglas[i][j] == 0) {
                System.out.printf("[%2d : E.I] ", tablero[i][j]);
            } else {
            System.out.printf("[%2d : R%d ] ", tablero[i][j], reglas[i][j]);
            }
        }
        System.out.println();
    }
System.out.println();
    }
}