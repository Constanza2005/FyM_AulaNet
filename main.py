"""
AulaNet - Interfaz gráfica (Tkinter).
Ejecutar:  python3 main.py   (en la misma carpeta que Base_datos.py y logica.py)
"""
import math
import re
import sys
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import messagebox, ttk

from Base_datos import Conexion
from logica import INALCANZABLE, MotorAcademico

# ======================= PERSONALIZACIÓN =======================
COLOR = {
    "fondo":   "#FFF4EB",   # Seashell
    "crema":   "#F6E0B6",   # Wheat
    "celeste": "#A6BCC9",   # Powder Blue
    "azul":    "#3E4B8E",   # French Blue
    "violeta": "#3D1534",   # Midnight Violet
    "blanco":  "#FFFFFF",
    # Colores del semáforo (no vienen en la paleta, pero combinan con ella)
    "verde":    "#2F6B52",
    "amarillo": "#8F5B0A",
    "rojo":     "#9B2D45",
}
if sys.platform.startswith("win"):
    FUENTE, FUENTE_TITULO = "Segoe UI", "Georgia"
else:
    FUENTE, FUENTE_TITULO = "DejaVu Sans", "DejaVu Serif"
TAMANO_VENTANA = "1120x720"
SEMESTRES_CARRERA = 12          # mayor número de semestre que se puede elegir
# Días sin clases (AAAA-MM-DD): no aparecen al registrar una falta.
# Feriados nacionales de agosto a diciembre 2026. Agrega aquí suspensiones o recesos.
FERIADOS = {
    "2026-08-15", "2026-09-18", "2026-09-19", "2026-10-12", "2026-10-31",
    "2026-11-01", "2026-12-08", "2026-12-25",
}
# ===============================================================

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"]
TIPOS = {"Lectiva": "Lectiva", "Práctica": "Practica"}        # texto visible: valor en la BD
MODALIDADES = ["Presencial", "Semipresencial", "Online"]
TEXTO_ESTADO = {"Verde": "Vas bien", "Amarillo": "Atención", "Rojo": "En riesgo",
                "Reprobado": "Reprobado", "Aprobado": "Aprobado"}
COLOR_FINAL = {"Aprobado": "verde", "Reprobado": "rojo", "Incompleta": "amarillo"}


# ---------- Formatos ----------
def num(valor):
    """5.5 -> '5,5'   None -> '–'"""
    return "–" if valor is None else f"{valor:.1f}".replace(".", ",")


def con_coma(texto):
    return re.sub(r"(\d)\.(\d)", r"\1,\2", texto)


def fecha_visible(fecha):
    if isinstance(fecha, str):
        fecha = date.fromisoformat(fecha)
    return fecha.strftime("%d-%m-%Y")


def leer_entero(texto, campo, minimo=1):
    try:
        valor = int(texto.strip())
    except ValueError:
        raise ValueError(f"{campo}: escribe un número entero.")
    if valor < minimo:
        raise ValueError(f"{campo}: debe ser {minimo} o más.")
    return valor


def leer_nota(texto):
    """Acepta '5,5' o '5.5'. Vacío significa pendiente (None)."""
    texto = texto.strip().replace(",", ".")
    if not texto:
        return None
    if not re.fullmatch(r"\d(\.\d)?", texto) or not 1.0 <= float(texto) <= 7.0:
        raise ValueError("La nota va de 1,0 a 7,0, con un decimal como máximo.")
    return float(texto)


def nombre_semestre(numero):
    return f"{numero}{'er' if numero in (1, 3) else 'º'} semestre"


def leer_fecha(texto):
    try:
        return datetime.strptime(texto.strip().replace("/", "-"), "%d-%m-%Y").date()
    except ValueError:
        raise ValueError(f"Escribe una fecha real, así: 10-08-{date.today().year}")


# ---------- Componentes ----------
def etiqueta(padre, texto, tam=10, color="violeta", negrita=False, titulo=False, **kw):
    fuente = (FUENTE_TITULO if titulo else FUENTE, tam, "bold" if negrita else "normal")
    kw.setdefault("bg", padre["bg"])
    return tk.Label(padre, text=texto, font=fuente, fg=COLOR[color], **kw)


def boton(padre, texto, accion, estilo="azul", **kw):
    fondo, letra, encima = {
        "azul":    ("azul", "fondo", "violeta"),
        "crema":   ("crema", "violeta", "celeste"),
        "celeste": ("celeste", "violeta", "crema"),
        "peligro": ("fondo", "rojo", "crema"),
    }[estilo]
    b = tk.Button(padre, text=texto, command=accion, font=(FUENTE, 10, "bold"),
                  bg=COLOR[fondo], fg=COLOR[letra], activebackground=COLOR[encima],
                  activeforeground=COLOR["fondo" if encima == "violeta" else "violeta"],
                  relief="flat", bd=0, highlightthickness=0, cursor="hand2",
                  padx=14, pady=7, **kw)
    return b


class AppAulaNet:
    def __init__(self, root, db=None):
        self._root = root
        self._db = db or Conexion()
        self._motor = MotorAcademico()
        self._id_actual = None
        self._id_semestre = None             # carpeta (semestre) que se está viendo
        self._pestana = 0
        self.construir_interfaz()

    # ================= PANTALLA PRINCIPAL =================
    def construir_interfaz(self):
        r = self._root
        r.title("AulaNet")
        r.geometry(TAMANO_VENTANA)
        r.minsize(980, 660)
        r.configure(bg=COLOR["fondo"])
        self._estilos()

        # Barra superior
        barra = tk.Frame(r, bg=COLOR["violeta"], padx=20, pady=12)
        barra.pack(fill="x")
        etiqueta(barra, "✦ AulaNet", 18, "crema", titulo=True, negrita=True).pack(side="left")
        etiqueta(barra, "Tus notas y tu asistencia, claras", 10, "celeste").pack(
            side="left", padx=14)
        boton(barra, "⚙  Mi semestre", self.modal_configuracion, "crema").pack(side="right")
        boton(barra, "✦  Avisos", lambda: self.mostrar_alertas_inicio(True), "celeste").pack(
            side="right", padx=8)

        # Menú lateral con las asignaturas
        lateral = tk.Frame(r, bg=COLOR["azul"], width=270, padx=12, pady=14)
        lateral.pack(side="left", fill="y")
        lateral.pack_propagate(False)
        etiqueta(lateral, "Mis semestres", 13, "fondo", titulo=True).pack(anchor="w")
        self._acciones = tk.Frame(lateral, bg=COLOR["azul"])
        self._acciones.pack(side="bottom", fill="x")

        lienzo = tk.Canvas(lateral, bg=COLOR["azul"], highlightthickness=0)
        lienzo.pack(fill="both", expand=True, pady=(10, 0))
        self._lista = tk.Frame(lienzo, bg=COLOR["azul"])
        item = lienzo.create_window(0, 0, window=self._lista, anchor="nw")
        lienzo.bind("<Configure>", lambda e: lienzo.itemconfigure(item, width=e.width))
        self._lista.bind("<Configure>",
                         lambda e: lienzo.configure(scrollregion=(0, 0, e.width, e.height)))

        def rueda(evento):
            if self._lista.winfo_height() > lienzo.winfo_height():
                arriba = evento.num == 4 or evento.delta > 0
                lienzo.yview_scroll(-1 if arriba else 1, "units")
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            lateral.bind(ev, lambda e: rueda(e))
            lienzo.bind(ev, rueda)
        self._rueda = rueda

        # Panel principal
        self._panel = tk.Frame(r, bg=COLOR["fondo"], padx=22, pady=16)
        self._panel.pack(side="left", fill="both", expand=True)
        self.refrescar_panel_ramo(None)

    def _estilos(self):
        s = ttk.Style(self._root)
        s.theme_use("clam")
        s.configure("Treeview", font=(FUENTE, 10), rowheight=28, borderwidth=0,
                    background=COLOR["blanco"], fieldbackground=COLOR["blanco"],
                    foreground=COLOR["violeta"])
        s.configure("Treeview.Heading", font=(FUENTE, 10, "bold"), relief="flat",
                    background=COLOR["celeste"], foreground=COLOR["violeta"], padding=5)
        s.map("Treeview", background=[("selected", COLOR["azul"])],
              foreground=[("selected", COLOR["fondo"])])
        s.map("Treeview.Heading", background=[("active", COLOR["celeste"])])
        s.configure("TNotebook", background=COLOR["fondo"], borderwidth=0)
        s.configure("TNotebook.Tab", font=(FUENTE, 10, "bold"), padding=(18, 6),
                    background=COLOR["crema"], foreground=COLOR["violeta"])
        s.map("TNotebook.Tab", background=[("selected", COLOR["azul"])],
              foreground=[("selected", COLOR["fondo"])],
              padding=[("selected", (18, 6))])
        s.configure("TCombobox", padding=5, fieldbackground=COLOR["blanco"])
        s.map("TCombobox", fieldbackground=[("readonly", COLOR["blanco"])])

    # ---------- Datos calculados de un ramo ----------
    def _asignatura(self, id_asig):
        """Busca la asignatura dentro del semestre que se está viendo."""
        return next((a for a in self._db.obtener_asignaturas(self._id_semestre)
                     if a["id"] == id_asig), None)

    def _calcular(self, asig):
        semestre = self._db.obtener_semestre(asig["semestre_id"])
        asistencia = self._motor.evaluar_asistencia(
            asig, self._db.obtener_inasistencias(asig["id"]),
            bool(semestre["es_trabajador_cuidador"]))
        notas = self._motor.evaluar_notas(asig, self._db.obtener_evaluaciones(asig["id"]))
        return asistencia, notas, self._motor.evaluar_estado(asistencia, notas)

    def _enlazar(self, widgets, accion):
        for w in widgets:
            w.bind("<Button-1>", lambda e: accion())
            for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                w.bind(ev, self._rueda)

    def _dibujar_lista(self, semestres, ramos):
        """Carpetas de semestres; la abierta muestra sus asignaturas."""
        for w in self._lista.winfo_children():
            w.destroy()
        if not semestres:
            etiqueta(self._lista, "Aún no tienes semestres.", 10, "celeste").pack(anchor="w")
        for sem in reversed(semestres):              # el más reciente arriba
            abierto = sem["id"] == self._id_semestre
            estado = "cerrado" if sem["cerrado"] else "activo"
            carpeta = boton(
                self._lista,
                f"{'▾' if abierto else '▸'} {nombre_semestre(sem['numero'])} · {estado}",
                lambda i=sem["id"]: self._abrir_semestre(i),
                "crema" if abierto else "celeste", anchor="w")
            carpeta.pack(fill="x", pady=(6, 0))
            for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                carpeta.bind(ev, self._rueda)
            if not abierto:
                continue
            if not ramos:
                etiqueta(self._lista, "Carpeta vacía.", 9, "celeste").pack(
                    anchor="w", padx=14, pady=4)
            for asig in ramos:
                self._tarjeta_lista(asig, bool(sem["cerrado"]))

    def _tarjeta_lista(self, asig, cerrado):
        if cerrado:                                  # se muestra el resultado guardado
            color = COLOR_FINAL[asig["estado_final"]]
            detalle = f"● {asig['estado_final']}"
            if asig["nota_final"] is not None:
                detalle += f" · {num(asig['nota_final'])}"
        else:
            estado = self._calcular(asig)[2]
            color = estado["color"]
            detalle = f"● {estado['estado']}"
            if estado["estado"] in ("Verde", "Amarillo", "Rojo"):
                detalle += f" · {TEXTO_ESTADO[estado['estado']]}"
        activo = asig["id"] == self._id_actual
        fondo = COLOR["fondo"] if activo else COLOR["blanco"]
        tarjeta = tk.Frame(self._lista, bg=fondo, cursor="hand2")
        tarjeta.pack(fill="x", pady=3, padx=(14, 0))
        franja = tk.Frame(tarjeta, bg=COLOR["crema" if activo else color], width=7)
        franja.pack(side="left", fill="y")
        texto = tk.Frame(tarjeta, bg=fondo, padx=10, pady=5)
        texto.pack(side="left", fill="x", expand=True)
        nombre = etiqueta(texto, asig["nombre"], 10, negrita=True, anchor="w",
                          wraplength=185, justify="left")
        nombre.pack(fill="x")
        sub = etiqueta(texto, detalle, 9, color, anchor="w")
        sub.pack(fill="x")
        self._enlazar((tarjeta, franja, texto, nombre, sub),
                      lambda i=asig["id"]: self.refrescar_panel_ramo(i))

    def _dibujar_acciones(self, semestres):
        """Botones bajo las carpetas, según el semestre abierto."""
        for w in self._acciones.winfo_children():
            w.destroy()
        activo = self._db.obtener_semestre_activo()
        viendo = self._db.obtener_semestre(self._id_semestre)

        def agregar(texto, accion, estilo):
            boton(self._acciones, texto, accion, estilo).pack(fill="x", pady=(8, 0))

        if viendo and not viendo["cerrado"]:
            agregar("+  Agregar asignatura", self.modal_nueva_asignatura, "crema")
            agregar("✓  Cerrar semestre",
                    lambda: self.accion_cerrar_semestre(viendo["id"]), "celeste")
        if activo is None:
            agregar("+  Nuevo semestre", self.modal_nuevo_semestre, "crema")
            if viendo and viendo["id"] == semestres[-1]["id"]:
                agregar("↶  Reabrir semestre",
                        lambda: self.accion_reabrir_semestre(viendo["id"]), "celeste")

    def _abrir_semestre(self, id_semestre):
        self._id_semestre = id_semestre
        self.refrescar_panel_ramo(None)

    def refrescar_panel_ramo(self, id_asig):
        """Vuelve a dibujar las carpetas y el detalle de la asignatura indicada."""
        semestres = self._db.obtener_semestres()
        if self._id_semestre not in [s["id"] for s in semestres]:
            activo = self._db.obtener_semestre_activo()
            ultimo = activo or (semestres[-1] if semestres else None)
            self._id_semestre = ultimo["id"] if ultimo else None
        ramos = (self._db.obtener_asignaturas(self._id_semestre)
                 if self._id_semestre else [])
        ids = [a["id"] for a in ramos]
        self._id_actual = id_asig if id_asig in ids else (ids[0] if ids else None)
        self._dibujar_lista(semestres, ramos)
        self._dibujar_acciones(semestres)
        for w in self._panel.winfo_children():
            w.destroy()
        if self._id_semestre is None:
            self._pantalla_bienvenida()
            return
        semestre = self._db.obtener_semestre(self._id_semestre)
        if self._id_actual is None:
            self._pantalla_vacia(semestre)
            return

        asig = self._asignatura(self._id_actual)
        cerrado = bool(semestre["cerrado"])
        i = asig["id"]

        # Título y acciones
        cab = tk.Frame(self._panel, bg=COLOR["fondo"])
        cab.pack(fill="x")
        if not cerrado:
            boton(cab, "Eliminar", lambda: self.accion_eliminar_asignatura(i), "peligro").pack(
                side="right", anchor="n")
            boton(cab, "✎ Editar", lambda: self.modal_editar_asignatura(i), "celeste").pack(
                side="right", anchor="n", padx=6)
        etiqueta(cab, asig["nombre"], 18, titulo=True, negrita=True, anchor="w",
                 wraplength=520, justify="left").pack(anchor="w")
        tipo = "Práctica" if asig["tipo"] == "Practica" else asig["tipo"]
        etiqueta(cab, f"{tipo} · {asig['modalidad']} · {asig['horas_totales']} horas pedagógicas",
                 10, "azul").pack(anchor="w")
        etiqueta(cab, f"{nombre_semestre(semestre['numero'])}: "
                 f"{fecha_visible(semestre['fecha_inicio'])} al "
                 f"{fecha_visible(semestre['fecha_termino'])}", 9, "azul").pack(anchor="w")

        # Semáforo (color + texto)
        if cerrado:
            color = COLOR_FINAL[asig["estado_final"]]
            titulo, mensaje = asig["estado_final"], "Semestre cerrado · solo lectura"
        else:
            asistencia, notas, estado = self._calcular(asig)
            color = estado["color"]
            titulo, mensaje = TEXTO_ESTADO[estado["estado"]], con_coma(estado["mensaje"])
        banda = tk.Frame(self._panel, bg=COLOR[color], padx=16, pady=9)
        banda.pack(fill="x", pady=10)
        etiqueta(banda, f"✦ {titulo.upper()}", 13, "blanco", negrita=True).pack(side="left")
        etiqueta(banda, mensaje, 11, "blanco").pack(side="left", padx=18)

        # Tarjetas
        fila = tk.Frame(self._panel, bg=COLOR["fondo"])
        fila.pack(fill="x")
        fila.columnconfigure((0, 1), weight=1, uniform="tarjetas")
        if cerrado:
            porcentaje = asig["asistencia_final"]
            izquierda = self._tarjeta_resultado(
                fila, "Asistencia final",
                "No se exige" if porcentaje is None else num(porcentaje) + "%")
            derecha = self._tarjeta_resultado(fila, "Nota final", num(asig["nota_final"]))
        else:
            izquierda = self._tarjeta_asistencia(fila, asig, asistencia)
            derecha = self._tarjeta_notas(fila, asig, asistencia, notas)
        izquierda.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        derecha.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        # Pestañas
        pestanas = ttk.Notebook(self._panel)
        pestanas.pack(fill="both", expand=True, pady=(10, 0))
        pestanas.add(self._pestana_evaluaciones(pestanas, i, cerrado), text="Evaluaciones")
        pestanas.add(self._pestana_faltas(pestanas, i, cerrado), text="Mis faltas")
        pestanas.select(self._pestana)
        pestanas.bind("<<NotebookTabChanged>>",
                      lambda e: setattr(self, "_pestana", pestanas.index("current")))

    def _caja_central(self, titulo):
        caja = tk.Frame(self._panel, bg=COLOR["crema"], padx=40, pady=30)
        caja.place(relx=0.5, rely=0.45, anchor="center")
        etiqueta(caja, titulo, 20, titulo=True, negrita=True).pack(pady=(0, 16))
        return caja

    def _pantalla_bienvenida(self):
        caja = self._caja_central("✦ ¡Hola! Empecemos")
        etiqueta(caja, "1.  Crea tu semestre actual", 12).pack(anchor="w")
        boton(caja, "+  Nuevo semestre", self.modal_nuevo_semestre).pack(
            anchor="w", padx=26, pady=(6, 16))
        if self._db.obtener_asignaturas(None):
            etiqueta(caja, "Las asignaturas que ya tenías se guardarán dentro de él.", 10,
                     "azul").pack(anchor="w", pady=(0, 12))
        etiqueta(caja, "2.  Agrega tus asignaturas y su horario", 12).pack(anchor="w")
        etiqueta(caja, "3.  Registra tus notas y faltas, y revisa el semáforo", 12).pack(
            anchor="w", pady=(8, 0))

    def _pantalla_vacia(self, semestre):
        caja = self._caja_central(f"✦ {nombre_semestre(semestre['numero'])}")
        if semestre["cerrado"]:
            etiqueta(caja, "Este semestre se cerró sin asignaturas.", 12).pack()
        else:
            etiqueta(caja, "Agrega tu primera asignatura y su horario.", 12).pack()
            boton(caja, "+  Agregar asignatura", self.modal_nueva_asignatura).pack(pady=(14, 0))

    def _tarjeta_resultado(self, padre, titulo, valor):
        t = self._tarjeta(padre, titulo)
        etiqueta(t, valor, 24, negrita=True).pack(anchor="w", pady=(6, 2))
        etiqueta(t, "Guardado al cerrar el semestre", 9, "azul").pack(anchor="w")
        return t

    def _tarjeta(self, padre, titulo):
        t = tk.Frame(padre, bg=COLOR["blanco"], padx=16, pady=12,
                     highlightbackground=COLOR["celeste"], highlightthickness=1)
        etiqueta(t, titulo, 12, "azul", titulo=True, negrita=True).pack(anchor="w")
        return t

    def _tarjeta_asistencia(self, padre, asig, a):
        t = self._tarjeta(padre, "Asistencia")
        if a["minimo"] is None:
            etiqueta(t, "No se exige", 22, negrita=True).pack(anchor="w", pady=(8, 2))
            etiqueta(t, "Las asignaturas online no controlan asistencia.", 10).pack(anchor="w")
            return t
        boton(t, "+ Registrar falta", lambda: self.accion_registrar_falta(asig["id"])).pack(
            side="bottom", anchor="w", pady=(8, 0))
        porcentaje = math.floor(a["porcentaje"] * 10) / 10     # nunca redondea hacia arriba
        etiqueta(t, num(porcentaje) + "%", 24, negrita=True).pack(anchor="w")

        # width pequeño: la barra se estira sola y no ensancha la tarjeta en pantallas chicas
        barra = tk.Canvas(t, width=100, height=14, bg=COLOR["fondo"], highlightthickness=0)
        barra.pack(fill="x", pady=4)

        def dibujar(e):
            barra.delete("all")
            color = "rojo" if a["bajo_minimo"] else "azul"
            barra.create_rectangle(0, 0, e.width * porcentaje / 100, 14,
                                   fill=COLOR[color], width=0)
            x = e.width * a["minimo"] / 100                    # marca del mínimo
            barra.create_line(x, 0, x, 14, fill=COLOR["violeta"], width=3)
        barra.bind("<Configure>", dibujar)

        horas = a["horas_disponibles"]
        texto = (f"Puedes faltar {horas} h pedagógicas más" if horas >= 0
                 else f"Superaste el límite por {-horas} h pedagógicas")
        etiqueta(t, texto, 11, "rojo" if horas < 0 else "violeta", negrita=True).pack(anchor="w")
        etiqueta(t, f"Mínimo exigido: {a['minimo']}% (marca en la barra)", 9, "azul").pack(
            anchor="w")
        return t

    def _tarjeta_notas(self, padre, asig, asistencia, n):
        t = self._tarjeta(padre, "Notas")
        final = n["nota_final"]
        etiqueta(t, num(final if final is not None else n["promedio_actual"]), 24,
                 negrita=True).pack(anchor="w")
        etiqueta(t, "Nota final" if final is not None else "Promedio parcial actual",
                 9, "azul").pack(anchor="w", pady=(0, 6))

        def linea(objetivo, valor):
            if valor is None:
                return
            texto = "ya no es posible" if valor == INALCANZABLE else f"necesitas un {num(valor)}"
            etiqueta(t, f"{objetivo}: {texto}", 11, negrita=True).pack(anchor="w")

        if n["eximido"]:
            etiqueta(t, "✦ ¡Te eximiste del examen!", 11, "verde", negrita=True).pack(anchor="w")
        if asistencia["bajo_minimo"]:          # Art. 34: ahora se exige 5,0
            linea("Para aprobar con tu asistencia", n["nota_necesaria_rescate"])
        else:
            linea("Para aprobar", n["nota_necesaria_aprobar"])
        linea("Para eximirte", n["nota_necesaria_eximir"])
        if n["nota_necesaria_aprobar"] is not None:
            etiqueta(t, "Suponiendo la misma nota en todo lo pendiente.", 9, "azul").pack(
                anchor="w")
        evals = self._db.obtener_evaluaciones(asig["id"])
        if not self._motor.validar_ponderaciones(evals):
            total = sum(e["ponderacion"] for e in evals if e["tipo"] == "Parcial")
            etiqueta(t, f"Parciales registrados: {total:g}% de 100%", 9, "amarillo").pack(
                anchor="w")
        return t

    def _tabla(self, padre, columnas):
        marco = tk.Frame(padre, bg=COLOR["blanco"])
        tabla = ttk.Treeview(marco, columns=[c[0] for c in columnas], show="headings",
                             height=3, selectmode="browse")
        for nombre, ancho in columnas:
            tabla.heading(nombre, text=nombre)
            tabla.column(nombre, width=ancho, anchor="w" if ancho > 150 else "center")
        barra = ttk.Scrollbar(marco, orient="vertical", command=tabla.yview)
        tabla.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        tabla.pack(side="left", fill="both", expand=True)
        return marco, tabla

    def _seleccion(self, tabla, que):
        if not tabla.selection():
            messagebox.showinfo("AulaNet", f"Primero haz clic en {que} de la tabla.",
                                parent=self._root)
            return None
        return int(tabla.selection()[0])

    def _pestana_evaluaciones(self, padre, id_asig, cerrado):
        marco = tk.Frame(padre, bg=COLOR["fondo"], pady=8)
        botones = tk.Frame(marco, bg=COLOR["fondo"])
        botones.pack(side="bottom", fill="x", pady=(8, 0))
        caja, tabla = self._tabla(marco, [("Evaluación", 200), ("Tipo", 90), ("Semana", 70),
                                          ("Fecha", 110), ("Vale", 70), ("Nota", 90)])
        caja.pack(fill="both", expand=True)
        inicio = self._db.obtener_semestre(self._id_semestre)["fecha_inicio"]
        for e in self._db.obtener_evaluaciones(id_asig):
            fecha = fecha_visible(self._motor.calcular_fecha_semana(inicio, e["semana"]))
            nota = "Pendiente" if e["nota"] is None else num(e["nota"])
            tabla.insert("", "end", iid=str(e["id"]), values=(
                e["nombre"], e["tipo"], e["semana"], fecha, f"{e['ponderacion']:g}%", nota))

        if cerrado:
            etiqueta(botones, "Semestre cerrado: solo lectura", 9, "azul").pack(side="left")
            return marco

        def con_seleccion(accion):
            elegido = self._seleccion(tabla, "una evaluación")
            if elegido is not None:
                accion(elegido)

        boton(botones, "+ Nueva evaluación",
              lambda: self.accion_gestionar_evaluacion(id_asig)).pack(side="left")
        boton(botones, "★ Poner nota", lambda: con_seleccion(self.accion_ingresar_nota),
              "crema").pack(side="left", padx=6)
        boton(botones, "✎ Editar", lambda: con_seleccion(
            lambda i: self.accion_gestionar_evaluacion(id_asig, i)), "celeste").pack(side="left")
        boton(botones, "Eliminar", lambda: con_seleccion(self._eliminar_evaluacion),
              "peligro").pack(side="left", padx=6)
        etiqueta(botones, "Doble clic: poner nota", 9, "azul").pack(side="right")
        tabla.bind("<Double-1>", lambda e: tabla.identify_row(e.y)
                   and self.accion_ingresar_nota(int(tabla.identify_row(e.y))))
        return marco

    def _pestana_faltas(self, padre, id_asig, cerrado):
        marco = tk.Frame(padre, bg=COLOR["fondo"], pady=8)
        botones = tk.Frame(marco, bg=COLOR["fondo"])
        botones.pack(side="bottom", fill="x", pady=(8, 0))
        caja, tabla = self._tabla(marco, [("Fecha", 220), ("Horas pedagógicas descontadas", 240)])
        caja.pack(fill="both", expand=True)
        for f in self._db.obtener_inasistencias(id_asig):
            dia = date.fromisoformat(f["fecha"])
            nombre = (DIAS + ["Domingo"])[dia.weekday()]
            tabla.insert("", "end", iid=str(f["id"]), values=(
                f"{nombre} {fecha_visible(dia)}", f["horas_descontadas"]))

        if cerrado:
            etiqueta(botones, "Semestre cerrado: solo lectura", 9, "azul").pack(side="left")
            return marco

        def deshacer():
            elegido = self._seleccion(tabla, "una falta")
            if elegido is not None:
                self.accion_deshacer_falta(elegido)
        boton(botones, "↶ Deshacer falta", deshacer, "celeste").pack(side="left")
        return marco

    # ================= VENTANAS EMERGENTES =================
    def _ventana(self, titulo):
        v = tk.Toplevel(self._root, bg=COLOR["fondo"])
        v.title(titulo)
        v.resizable(False, False)
        v.transient(self._root)
        v.bind("<Escape>", lambda e: v.destroy())
        cuerpo = tk.Frame(v, bg=COLOR["fondo"], padx=26, pady=20)
        cuerpo.pack(fill="both", expand=True)
        etiqueta(cuerpo, "✦ " + titulo, 15, titulo=True, negrita=True).pack(
            anchor="w", pady=(0, 8))
        return v, cuerpo

    def _mostrar(self, v):
        """Centra la ventana y bloquea la principal mientras esté abierta."""
        v.update_idletasks()
        x = self._root.winfo_rootx() + (self._root.winfo_width() - v.winfo_reqwidth()) // 2
        y = self._root.winfo_rooty() + (self._root.winfo_height() - v.winfo_reqheight()) // 3
        v.geometry(f"+{max(x, 0)}+{max(y, 0)}")

        def bloquear():
            if v.winfo_exists():
                try:
                    v.grab_set()
                except tk.TclError:            # la ventana aún no es visible
                    v.after(50, bloquear)
        bloquear()

    def _campo(self, cuerpo, texto, valor="", opciones=None):
        etiqueta(cuerpo, texto, 10, negrita=True).pack(anchor="w", pady=(8, 2))
        var = tk.StringVar(value=valor)
        if opciones:
            w = ttk.Combobox(cuerpo, textvariable=var, values=opciones, state="readonly",
                             font=(FUENTE, 10), width=38)
        else:
            w = tk.Entry(cuerpo, textvariable=var, font=(FUENTE, 11), width=36, relief="flat",
                         bg=COLOR["blanco"], fg=COLOR["violeta"], highlightthickness=1,
                         highlightbackground=COLOR["celeste"], highlightcolor=COLOR["azul"],
                         disabledbackground=COLOR["crema"])
        w.pack(anchor="w", fill="x", ipady=0 if opciones else 4)
        return var, w

    def _botones_guardar(self, v, cuerpo, guardar, texto="Guardar"):
        """Botones finales. Enter también guarda; los errores se muestran en un aviso."""
        def intentar(_=None):
            try:
                destino = guardar()
            except ValueError as error:
                messagebox.showerror("Revisa los datos", str(error), parent=v)
                return
            v.destroy()
            self.refrescar_panel_ramo(destino or self._id_actual)
        fila = tk.Frame(cuerpo, bg=COLOR["fondo"])
        fila.pack(fill="x", pady=(18, 0))
        boton(fila, texto, intentar).pack(side="right")
        boton(fila, "Cancelar", v.destroy, "celeste").pack(side="right", padx=8)
        v.bind("<Return>", intentar)

    def modal_configuracion(self):
        """Edita el semestre activo; si no hay uno, permite crearlo."""
        activo = self._db.obtener_semestre_activo()
        if activo is None:
            self.modal_nuevo_semestre()
        else:
            self._formulario_semestre(activo)

    def modal_nuevo_semestre(self):
        self._formulario_semestre(None)

    def _formulario_semestre(self, semestre):
        usados = [s["numero"] for s in self._db.obtener_semestres()]
        anterior = None if usados else self._db.obtener_configuracion_anterior()
        if semestre:
            numero_ini, trabaja_ini = semestre["numero"], semestre["es_trabajador_cuidador"]
            inicio_ini = fecha_visible(semestre["fecha_inicio"])
            termino_ini = fecha_visible(semestre["fecha_termino"])
        else:
            numero_ini = min(max(usados, default=0) + 1, SEMESTRES_CARRERA)
            guardada = anterior and anterior["fecha_inicio_semestre"]
            inicio_ini = fecha_visible(guardada) if guardada else ""
            termino_ini = ""
            trabaja_ini = anterior["es_trabajador_cuidador"] if anterior else False

        v, c = self._ventana("Mi semestre" if semestre else "Nuevo semestre")
        numero, lista = self._campo(c, "¿Qué semestre de tu carrera es?", str(numero_ini),
                                    [str(n) for n in range(1, SEMESTRES_CARRERA + 1)])
        inicio, entrada = self._campo(c, "Fecha de inicio (DD-MM-AAAA)", inicio_ini)
        termino, _ = self._campo(c, "Fecha de término (DD-MM-AAAA)", termino_ini)
        trabaja = tk.BooleanVar(value=bool(trabaja_ini))
        tk.Checkbutton(c, text="Estoy acreditado/a como trabajador/a o cuidador/a",
                       variable=trabaja, font=(FUENTE, 10), bg=COLOR["fondo"],
                       fg=COLOR["violeta"], activebackground=COLOR["fondo"],
                       selectcolor=COLOR["blanco"], highlightthickness=0).pack(
            anchor="w", pady=(14, 0))
        etiqueta(c, "En asignaturas presenciales, el mínimo de asistencia pasa a 50%.",
                 9, "azul").pack(anchor="w")

        def guardar():
            desde, hasta = leer_fecha(inicio.get()), leer_fecha(termino.get())
            sin_cambio = semestre and desde.isoformat() == semestre["fecha_inicio"]
            if not sin_cambio and desde.year != date.today().year:   # solo el año actual
                raise ValueError(f"El año de inicio debe ser {date.today().year} (el actual).")
            if hasta <= desde:
                raise ValueError("La fecha de término debe ser posterior a la de inicio.")
            if (hasta - desde).days > 366:
                raise ValueError("Un semestre no puede durar más de un año. Revisa el año.")
            datos = (int(numero.get()), desde.isoformat(), hasta.isoformat(), trabaja.get())
            if semestre:
                self._db.actualizar_semestre(semestre["id"], *datos)
                self._id_semestre = semestre["id"]
            else:
                self._id_semestre = self._db.crear_semestre(*datos)

        self._botones_guardar(v, c, guardar)
        entrada.focus_set()
        self._mostrar(v)

    def accion_cerrar_semestre(self, id_semestre):
        semestre = self._db.obtener_semestre(id_semestre)
        resultados, pendientes = [], []
        for asig in self._db.obtener_asignaturas(id_semestre):
            asistencia, notas, _ = self._calcular(asig)
            resumen = self._motor.resumen_cierre(asistencia, notas)
            resultados.append({"id": asig["id"], **resumen})
            if notas["nota_final"] is None:
                pendientes.append(asig["nombre"])
        texto = (f"¿Cerrar el {nombre_semestre(semestre['numero'])}?\n"
                 "Sus resultados quedarán guardados y no se podrá modificar.")
        if date.today().isoformat() < semestre["fecha_termino"]:
            texto += (f"\n\nOjo: aún no llega la fecha de término "
                      f"({fecha_visible(semestre['fecha_termino'])}).")
        if pendientes:
            texto += "\n\nCon notas pendientes: " + ", ".join(pendientes)
        if messagebox.askyesno("Cerrar semestre", texto, icon="warning", parent=self._root):
            self._db.cerrar_semestre(id_semestre, resultados)
            self.refrescar_panel_ramo(None)

    def accion_reabrir_semestre(self, id_semestre):
        if messagebox.askyesno(
                "Reabrir semestre",
                "Podrás volver a modificarlo. Los resultados se calcularán de nuevo "
                "cuando lo cierres.", parent=self._root):
            self._db.reabrir_semestre(id_semestre)
            self.refrescar_panel_ramo(None)

    def modal_nueva_asignatura(self):
        self._formulario_asignatura()

    def modal_editar_asignatura(self, id_asig):
        self._formulario_asignatura(id_asig)

    def _formulario_asignatura(self, id_asig=None):
        asig = self._asignatura(id_asig) if id_asig else None
        horario = ({b["dia_semana"]: b["horas_pedagogicas"]
                    for b in self._db.obtener_horario_asignatura(id_asig)} if asig else {})
        v, c = self._ventana("Editar asignatura" if asig else "Nueva asignatura")
        nombre, entrada = self._campo(c, "Nombre", asig["nombre"] if asig else "")
        tipo_actual = "Práctica" if asig and asig["tipo"] == "Practica" else "Lectiva"
        tipo, _ = self._campo(c, "Tipo", tipo_actual, list(TIPOS))
        modalidad, lista_mod = self._campo(
            c, "Modalidad", asig["modalidad"] if asig else "Presencial", MODALIDADES)
        totales, _ = self._campo(c, "Horas pedagógicas totales del semestre",
                                 asig["horas_totales"] if asig else "")
        presenciales, entrada_pres = self._campo(
            c, "Horas pedagógicas presenciales del semestre",
            asig["horas_presenciales"] if asig else "")

        etiqueta(c, "Horario: horas pedagógicas por día (0 = sin clase)", 10, negrita=True).pack(
            anchor="w", pady=(12, 4))
        rejilla = tk.Frame(c, bg=COLOR["fondo"])
        rejilla.pack(anchor="w")
        dias, selectores = {}, []
        for col, dia in enumerate(DIAS):
            etiqueta(rejilla, dia[:3], 9, "azul").grid(row=0, column=col)
            dias[dia] = tk.StringVar(value=horario.get(dia, 0))
            s = tk.Spinbox(rejilla, from_=0, to=12, textvariable=dias[dia], width=3,
                           font=(FUENTE, 11), justify="center", relief="flat",
                           bg=COLOR["blanco"], fg=COLOR["violeta"])
            s.grid(row=1, column=col, padx=4)
            selectores.append(s)
        # El Spinbox reinicia su variable al crearse, así que se vuelve a escribir
        for dia, var in dias.items():
            var.set(horario.get(dia, 0))

        def ajustar(*_):
            """Presencial: horas presenciales = totales. Online: 0 y sin horario."""
            m = modalidad.get()
            entrada_pres.configure(state="normal")
            if m == "Presencial":
                presenciales.set(totales.get())
                entrada_pres.configure(state="disabled")
            elif m == "Online":
                presenciales.set("0")
                entrada_pres.configure(state="disabled")
            for s in selectores:
                s.configure(state="disabled" if m == "Online" else "normal")

        def cambio_modalidad(_):
            if modalidad.get() == "Semipresencial":
                presenciales.set("")
            ajustar()
        lista_mod.bind("<<ComboboxSelected>>", cambio_modalidad)
        totales.trace_add("write", ajustar)
        ajustar()

        def guardar():
            if not nombre.get().strip():
                raise ValueError("Escribe el nombre de la asignatura.")
            online = modalidad.get() == "Online"
            datos = {
                "nombre": nombre.get().strip(), "tipo": TIPOS[tipo.get()],
                "modalidad": modalidad.get(),
                "horas_totales": leer_entero(totales.get(), "Horas totales"),
                "horas_presenciales": 0 if online else leer_entero(
                    presenciales.get(), "Horas presenciales"),
            }
            if datos["horas_presenciales"] > datos["horas_totales"]:
                raise ValueError("Las horas presenciales no pueden superar las totales.")
            bloques = []
            if not online:
                for dia, var in dias.items():
                    horas = leer_entero(var.get() or "0", dia, minimo=0)
                    if horas:
                        bloques.append({"dia_semana": dia, "horas_pedagogicas": horas})
                if not bloques:
                    raise ValueError("Marca las horas de al menos un día de clase.")
            if asig:
                if not self._motor.REGLAS_ASIGNATURA[
                        (datos["tipo"], datos["modalidad"])]["tiene_examen"]:
                    if any(e["tipo"] == "Examen"
                           for e in self._db.obtener_evaluaciones(id_asig)):
                        raise ValueError("Ese tipo de asignatura no tiene examen. "
                                         "Elimina primero el examen registrado.")
                self._db.actualizar_asignatura(id_asig, datos, bloques)
                return id_asig
            return self._db.agregar_asignatura(datos, bloques)

        self._botones_guardar(v, c, guardar)
        entrada.focus_set()
        self._mostrar(v)

    # ================= ACCIONES =================
    def accion_eliminar_asignatura(self, id_asig):
        asig = self._asignatura(id_asig)
        if messagebox.askyesno(
                "Eliminar asignatura",
                f"¿Eliminar «{asig['nombre']}»?\nSe borrarán sus notas, faltas y horario.",
                icon="warning", parent=self._root):
            self._db.eliminar_asignatura(id_asig)
            self.refrescar_panel_ramo(None)

    def _clases_sin_falta(self, id_asig):
        """Días de clase del semestre hasta hoy, del más reciente al más antiguo."""
        horario = {b["dia_semana"]: b["horas_pedagogicas"]
                   for b in self._db.obtener_horario_asignatura(id_asig)}
        usadas = {f["fecha"] for f in self._db.obtener_inasistencias(id_asig)}
        semestre = self._db.obtener_semestre(self._id_semestre)
        inicio = date.fromisoformat(semestre["fecha_inicio"])
        termino = date.fromisoformat(semestre["fecha_termino"])
        dia, clases = min(date.today(), termino), {}
        while dia >= inicio:
            if dia.weekday() < 6 and DIAS[dia.weekday()] in horario \
                    and dia.isoformat() not in usadas | FERIADOS:
                nombre = DIAS[dia.weekday()]
                texto = f"{nombre} {fecha_visible(dia)}  ({horario[nombre]} h)"
                clases[texto] = (dia.isoformat(), horario[nombre])
            dia -= timedelta(days=1)
        return clases

    def accion_registrar_falta(self, id_asig):
        clases = self._clases_sin_falta(id_asig)
        if not clases:
            messagebox.showinfo("Sin clases", "No hay clases pasadas sin registrar.",
                                parent=self._root)
            return
        v, c = self._ventana("Registrar falta")
        elegida, lista = self._campo(c, "¿A qué clase faltaste?", next(iter(clases)),
                                     list(clases))

        def guardar():
            fecha, horas = clases[elegida.get()]
            self._db.registrar_falta(id_asig, fecha, horas)
            self._pestana = 1

        self._botones_guardar(v, c, guardar, "Registrar")
        lista.focus_set()
        self._mostrar(v)

    def accion_deshacer_falta(self, id_falta):
        if messagebox.askyesno("Deshacer falta", "¿Quitar esta falta del historial?",
                               parent=self._root):
            self._db.eliminar_falta(id_falta)
            self.refrescar_panel_ramo(self._id_actual)

    def accion_gestionar_evaluacion(self, id_asig, id_eval=None):
        """Crea una evaluación, o edita la indicada en id_eval."""
        asig = self._asignatura(id_asig)
        evals = self._db.obtener_evaluaciones(id_asig)
        actual = next((e for e in evals if e["id"] == id_eval), None)
        otras = [e for e in evals if e["id"] != id_eval]
        regla = self._motor.REGLAS_ASIGNATURA[(asig["tipo"], asig["modalidad"])]
        libre = 100 - sum(e["ponderacion"] for e in otras if e["tipo"] == "Parcial")
        tipos = ["Parcial"]
        if regla["tiene_examen"] and not any(e["tipo"] == "Examen" for e in otras):
            tipos.append("Examen")

        v, c = self._ventana("Editar evaluación" if actual else "Nueva evaluación")
        nombre, entrada = self._campo(c, "Nombre (ej.: Prueba 1)",
                                      actual["nombre"] if actual else "")
        tipo, lista_tipo = self._campo(c, "Tipo", actual["tipo"] if actual else "Parcial", tipos)
        sem = self._db.obtener_semestre(asig["semestre_id"])
        duracion = (date.fromisoformat(sem["fecha_termino"])
                    - date.fromisoformat(sem["fecha_inicio"])).days // 7 + 1
        if actual:
            duracion = max(duracion, actual["semana"])
        semana, _ = self._campo(c, "Semana del semestre",
                                actual["semana"] if actual else "",
                                [str(n) for n in range(1, duracion + 1)])
        peso, entrada_peso = self._campo(c, "¿Cuánto vale? (%)",
                                         f"{actual['ponderacion']:g}" if actual else "")
        ayuda = etiqueta(c, "", 9, "azul")
        ayuda.pack(anchor="w")
        nota, _ = self._campo(c, "Nota (déjala vacía si está pendiente)",
                              num(actual["nota"]) if actual and actual["nota"] else "")

        def ajustar(_=None):
            entrada_peso.configure(state="normal")
            if tipo.get() == "Examen":
                peso.set("25")
                entrada_peso.configure(state="disabled")
                ayuda.configure(text="El examen siempre vale 25% de la nota final.")
            else:
                if _ is not None:
                    peso.set("")
                ayuda.configure(text=f"Te queda {libre:g}% por asignar en parciales.")
        lista_tipo.bind("<<ComboboxSelected>>", ajustar)
        ajustar()

        def guardar():
            if not nombre.get().strip():
                raise ValueError("Escribe un nombre para la evaluación.")
            try:
                ponderacion = float(peso.get().strip().replace(",", ".").rstrip("%"))
            except ValueError:
                raise ValueError("Escribe cuánto vale, por ejemplo: 30")
            if tipo.get() == "Parcial" and not 0 < ponderacion <= libre + 0.001:
                raise ValueError(f"El porcentaje debe ser mayor que 0 y como máximo {libre:g}%.")
            datos = {"nombre": nombre.get().strip(), "tipo": tipo.get(),
                     "semana": leer_entero(semana.get(), "Semana"),
                     "ponderacion": ponderacion, "nota": leer_nota(nota.get())}
            if actual:
                self._db.actualizar_evaluacion(id_eval, datos)
            else:
                self._db.agregar_evaluacion(id_asig, datos)
            self._pestana = 0

        self._botones_guardar(v, c, guardar)
        entrada.focus_set()
        self._mostrar(v)

    def accion_ingresar_nota(self, id_eval):
        actual = next(e for e in self._db.obtener_evaluaciones(self._id_actual)
                      if e["id"] == id_eval)
        v, c = self._ventana("Poner nota")
        etiqueta(c, actual["nombre"], 11, "azul").pack(anchor="w")
        nota, entrada = self._campo(c, "Nota de 1,0 a 7,0 (vacía = pendiente)",
                                    num(actual["nota"]) if actual["nota"] else "")

        def guardar():
            self._db.registrar_nota(id_eval, leer_nota(nota.get()))

        self._botones_guardar(v, c, guardar)
        entrada.focus_set()
        entrada.select_range(0, "end")
        self._mostrar(v)

    def _eliminar_evaluacion(self, id_eval):
        if messagebox.askyesno("Eliminar evaluación", "¿Eliminar esta evaluación y su nota?",
                               icon="warning", parent=self._root):
            self._db.eliminar_evaluacion(id_eval)
            self.refrescar_panel_ramo(self._id_actual)

    # ================= AVISOS =================
    def _juntar_avisos(self):
        """Solo revisa el semestre activo."""
        avisos: list = []
        activo = self._db.obtener_semestre_activo()
        if activo is None:
            return avisos
        for asig in self._db.obtener_asignaturas(activo["id"]):
            _, notas, estado = self._calcular(asig)
            if estado["estado"] in ("Rojo", "Reprobado"):
                avisos.append((estado["color"],
                               f"{asig['nombre']}: {con_coma(estado['mensaje'])}"))
            for e in self._motor.verificar_alertas_eval(
                    activo["fecha_inicio"], self._db.obtener_evaluaciones(asig["id"]),
                    date.today()):
                if e["tipo"] == "Examen" and notas["eximido"]:
                    continue
                if e["dias"] > 1:
                    cuando = f"en {e['dias']} días"
                elif e["dias"] == 1:
                    cuando = "mañana"
                else:
                    cuando = "esta semana"
                avisos.append(("azul", f"{asig['nombre']}: {e['nombre']} {cuando} "
                                       f"(semana {e['semana']})"))
        return avisos

    def mostrar_alertas_inicio(self, mostrar_vacio=False):
        """Al abrir solo aparece si hay algo que avisar."""
        avisos = self._juntar_avisos()
        if not avisos and not mostrar_vacio:
            return
        v, c = self._ventana("Avisos")
        if not avisos:
            etiqueta(c, "Todo en orden: no tienes avisos.", 11).pack(anchor="w")
        for color, texto in avisos[:10]:
            etiqueta(c, "● " + texto, 11, color, anchor="w", justify="left",
                     wraplength=460).pack(fill="x", pady=3)
        if len(avisos) > 10:
            etiqueta(c, f"…y {len(avisos) - 10} más.", 10).pack(anchor="w")
        listo = boton(c, "Entendido", v.destroy)
        listo.pack(anchor="e", pady=(16, 0))
        v.bind("<Return>", lambda e: v.destroy())
        listo.focus_set()
        self._mostrar(v)


def main():
    root = tk.Tk()
    try:
        app = AppAulaNet(root)
    except RuntimeError as error:             # base de datos con estructura antigua
        root.withdraw()
        messagebox.showerror("AulaNet", str(error))
        return
    root.after(400, app.mostrar_alertas_inicio)
    root.mainloop()


if __name__ == "__main__":
    main()
