#!/usr/bin/env python3
"""gestormemoria - Simulación de memoria con particiones dinámicas.

Uso:  python gestormemoria.py [fichero_de_procesos]
Algoritmos de asignación: mejor hueco y peor hueco.
"""
import sys
from collections import deque
from dataclasses import dataclass

MEMORIA_TOTAL = 2000
UNIDAD = 100
FICHERO_SALIDA = "particiones.txt"


# ---------------------------------------------------------------- Estructuras
@dataclass
class Proceso:
    nombre: str
    llegada: int
    memoria: int      # memoria pedida
    duracion: int

    @property
    def tamano(self):
        """Memoria pedida redondeada hacia arriba a múltiplos de UNIDAD."""
        return (self.memoria + UNIDAD - 1) // UNIDAD * UNIDAD


@dataclass
class Particion:
    inicio: int
    tamano: int
    proceso: Proceso = None   # None significa que es un hueco
    fin: int = None           # instante en el que el proceso saldrá

    @property
    def libre(self):
        return self.proceso is None


# ------------------------------------------------- Los dos algoritmos pedidos
def mejor_hueco(particiones, tamano):
    """Índice del hueco MÁS PEQUEÑO en el que cabe, o None si no cabe."""
    elegido = None
    for i, p in enumerate(particiones):
        if p.libre and p.tamano >= tamano:
            # '<' estricto: en caso de empate se queda la dirección más baja
            if elegido is None or p.tamano < particiones[elegido].tamano:
                elegido = i
    return elegido


def peor_hueco(particiones, tamano):
    """Índice del hueco MÁS GRANDE en el que cabe, o None si no cabe."""
    elegido = None
    for i, p in enumerate(particiones):
        if p.libre and p.tamano >= tamano:
            if elegido is None or p.tamano > particiones[elegido].tamano:
                elegido = i
    return elegido


ALGORITMOS = {"1": ("Mejor hueco", mejor_hueco), "2": ("Peor hueco", peor_hueco)}


# ------------------------------------------------------- Gestión de memoria
class Memoria:
    """Lista de particiones contiguas, ordenada por dirección de inicio."""

    def __init__(self, total=MEMORIA_TOTAL):
        self.particiones = [Particion(0, total)]

    def asignar(self, proceso, algoritmo, instante):
        i = algoritmo(self.particiones, proceso.tamano)
        if i is None:
            return False
        hueco = self.particiones[i]
        sobrante = hueco.tamano - proceso.tamano
        self.particiones[i] = Particion(hueco.inicio, proceso.tamano,
                                        proceso, instante + proceso.duracion)
        if sobrante > 0:   # el resto del hueco queda como un hueco nuevo
            self.particiones.insert(
                i + 1, Particion(hueco.inicio + proceso.tamano, sobrante))
        return True

    def liberar(self, particion):
        particion.proceso = None
        particion.fin = None
        self._fusionar_huecos()

    def _fusionar_huecos(self):
        i = 0
        while i < len(self.particiones) - 1:
            actual, siguiente = self.particiones[i], self.particiones[i + 1]
            if actual.libre and siguiente.libre:
                actual.tamano += siguiente.tamano
                del self.particiones[i + 1]
            else:
                i += 1

    def terminan_en(self, instante):
        return [p for p in self.particiones if not p.libre and p.fin == instante]

    def foto(self):
        """Copia inmutable del estado: (inicio, nombre o 'hueco', tamaño)."""
        return [(p.inicio, "hueco" if p.libre else p.proceso.nombre, p.tamano)
                for p in self.particiones]

    def ocupada(self):
        return any(not p.libre for p in self.particiones)


# ---------------------------------------------------------------- Simulación
def simular(procesos, algoritmo):
    """Devuelve la lista de estados: (instante, evento, foto, cola)."""
    memoria = Memoria()
    # sorted es estable: a igual llegada se respeta el orden del fichero
    pendientes = deque(sorted(procesos, key=lambda p: p.llegada))
    cola = deque()      # procesos que han llegado pero todavía no caben
    historial = []
    t = 0

    def anotar(evento):
        historial.append((t, evento, memoria.foto(), [p.nombre for p in cola]))

    def cargar_cola():
        # FIFO estricta: si el primero no cabe, los demás esperan detrás
        while cola and memoria.asignar(cola[0], algoritmo, t):
            p = cola.popleft()
            anotar(f"Entra {p.nombre}")

    while pendientes or cola or memoria.ocupada():
        # 1) Salidas (de menor a mayor dirección)
        for particion in memoria.terminan_en(t):
            nombre = particion.proceso.nombre
            memoria.liberar(particion)
            anotar(f"Sale {nombre}")
        # 2) Procesos que ya estaban esperando
        cargar_cola()
        # 3) Llegadas de este instante
        while pendientes and pendientes[0].llegada == t:
            cola.append(pendientes.popleft())
            cargar_cola()
        t += 1
    return historial


def linea(instante, foto):
    return f"{instante} " + " ".join(f"[{i} {e} {s}]" for i, e, s in foto)


# ---------------------------------------------------------- Entrada / salida
def leer_procesos(ruta):
    procesos, nombres = [], set()
    with open(ruta, encoding="utf-8-sig") as f:
        for n, texto in enumerate(f, 1):
            campos = texto.split()
            if not campos:
                continue
            try:
                if len(campos) != 4:
                    raise ValueError("se esperaban 4 campos")
                p = Proceso(campos[0], *map(int, campos[1:]))
                if p.llegada < 0 or p.memoria <= 0 or p.duracion <= 0:
                    raise ValueError("llegada >= 0, memoria > 0 y duración > 0")
                if p.tamano > MEMORIA_TOTAL:
                    raise ValueError(f"no cabe en una memoria de {MEMORIA_TOTAL}")
                if p.nombre in nombres or p.nombre == "hueco":
                    raise ValueError("nombre de proceso repetido o reservado")
            except ValueError as error:
                raise ValueError(f"línea {n} ('{texto.strip()}'): {error}")
            nombres.add(p.nombre)
            procesos.append(p)
    if not procesos:
        raise ValueError("el fichero no contiene procesos")
    return procesos


def guardar(historial, ruta=FICHERO_SALIDA):
    with open(ruta, "w", encoding="utf-8") as f:
        for instante, _, foto, _ in historial:
            f.write(linea(instante, foto) + "\n")


# ------------------------------------------------------ Representación gráfica
COLORES = ["#8ECAE6", "#FFB703", "#90BE6D", "#F4A6A6", "#CDB4DB",
           "#F9C74F", "#43AA8B", "#F8961E", "#A3B1C6", "#E5989B"]


def mostrar_grafico(historial, procesos, titulo):
    """Ventana con el mapa de memoria paso a paso y la evolución completa."""
    try:
        import tkinter as tk
        raiz = tk.Tk()
    except Exception as error:   # sin tkinter o sin entorno gráfico
        print(f"No se puede abrir la ventana gráfica: {error}")
        return

    color = {p.nombre: COLORES[i % len(COLORES)] for i, p in enumerate(procesos)}
    color["hueco"] = "#EEEEEE"
    raiz.title(f"gestormemoria - {titulo}")
    ANCHO, MARGEN = 1000, 40
    escala = (ANCHO - 2 * MARGEN) / MEMORIA_TOTAL
    lienzo = tk.Canvas(raiz, width=ANCHO, height=530, bg="white")
    lienzo.pack()
    paso, animando = 0, None

    def dibujar():
        lienzo.delete("all")
        instante, evento, foto, cola = historial[paso]
        lienzo.create_text(MARGEN, 25, anchor="w", font=("Arial", 15, "bold"),
                           text=f"{titulo}   ·   t = {instante}   ·   {evento}")
        lienzo.create_text(ANCHO - MARGEN, 25, anchor="e",
                           text=f"Paso {paso + 1} de {len(historial)}")
        # Barra con el estado actual
        for inicio, estado, tam in foto:
            x0 = MARGEN + inicio * escala
            x1 = x0 + tam * escala
            lienzo.create_rectangle(x0, 55, x1, 135, fill=color[estado])
            lienzo.create_text((x0 + x1) / 2, 95, text=f"{estado}\n{tam}",
                               justify="center")
            lienzo.create_text(x0, 148, text=str(inicio), font=("Arial", 8))
        lienzo.create_text(ANCHO - MARGEN, 148, text=str(MEMORIA_TOTAL),
                           font=("Arial", 8))
        libres = [s for _, e, s in foto if e == "hueco"]
        lienzo.create_text(
            MARGEN, 172, anchor="w",
            text=f"Libre: {sum(libres)}    Huecos: {len(libres)}    "
                 f"Mayor hueco: {max(libres, default=0)}    "
                 f"Cola de espera: {', '.join(cola) or 'vacía'}")
        # Evolución: una fila por cada paso de la simulación
        lienzo.create_text(MARGEN, 198, anchor="w", font=("Arial", 11, "bold"),
                           text="Evolución (una fila por entrada o salida)")
        alto = min(18, 310 / len(historial))
        for n, (t, _, f, _) in enumerate(historial):
            y = 212 + n * alto
            for inicio, estado, tam in f:
                x0 = MARGEN + inicio * escala
                lienzo.create_rectangle(x0, y, x0 + tam * escala, y + alto,
                                        fill=color[estado], outline="white")
                if estado != "hueco" and alto >= 11:
                    lienzo.create_text(x0 + tam * escala / 2, y + alto / 2,
                                       text=estado, font=("Arial", 7))
            if alto >= 9:
                lienzo.create_text(MARGEN - 5, y + alto / 2, anchor="e",
                                   text=str(t), font=("Arial", 7))
            if n == paso:
                lienzo.create_rectangle(MARGEN, y, ANCHO - MARGEN, y + alto,
                                        width=2, outline="black")

    def ir(n):
        nonlocal paso
        paso = max(0, min(n, len(historial) - 1))
        dibujar()

    def parar():
        nonlocal animando
        if animando:
            raiz.after_cancel(animando)
            animando = None

    def avanzar():
        nonlocal animando
        animando = None
        if paso < len(historial) - 1:
            ir(paso + 1)
            animando = raiz.after(900, avanzar)

    def reproducir():
        nonlocal animando
        parar()
        if paso == len(historial) - 1:
            ir(0)
        animando = raiz.after(900, avanzar)

    def manual(n):
        parar()
        ir(n)

    botones = tk.Frame(raiz)
    botones.pack(pady=6)
    for texto, accion in [("|< Inicio", lambda: manual(0)),
                          ("< Anterior", lambda: manual(paso - 1)),
                          ("Reproducir", reproducir),
                          ("Pausa", parar),
                          ("Siguiente >", lambda: manual(paso + 1)),
                          ("Final >|", lambda: manual(len(historial) - 1))]:
        tk.Button(botones, text=texto, width=11, command=accion).pack(side="left", padx=3)
    raiz.bind("<Left>", lambda e: manual(paso - 1))
    raiz.bind("<Right>", lambda e: manual(paso + 1))
    dibujar()
    raiz.mainloop()


# --------------------------------------------------------------------- Menú
def main():
    ruta = sys.argv[1] if len(sys.argv) > 1 else "procesos.txt"
    try:
        procesos = leer_procesos(ruta)
    except (OSError, ValueError) as error:
        sys.exit(f"Error al leer '{ruta}': {error}")

    try:
        while True:
            print("\n=== gestormemoria ===")
            print("1. Mejor hueco\n2. Peor hueco\n0. Salir")
            opcion = input("Opción: ").strip()
            if opcion == "0":
                break
            if opcion not in ALGORITMOS:
                print("Opción no válida.")
                continue
            nombre, algoritmo = ALGORITMOS[opcion]
            historial = simular(procesos, algoritmo)
            guardar(historial)
            print(f"\n--- {nombre} ---")
            for instante, _, foto, _ in historial:
                print(linea(instante, foto))
            print(f"Resultado guardado en {FICHERO_SALIDA}")
            if input("¿Mostrar gráfico? (s/n): ").strip().lower().startswith("s"):
                mostrar_grafico(historial, procesos, nombre)
    except (EOFError, KeyboardInterrupt):
        print()


if __name__ == "__main__":
    main()
