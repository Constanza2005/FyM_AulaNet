"""
Capa de datos de AulaNet (SQLite3).

Uso desde main.py:
    from Base_datos import Conexion
    db = Conexion()          # crea BD_AulaNet.db y sus tablas si no existen

Los datos inválidos (nota 8.0, tipo mal escrito, falta repetida, etc.)
lanzan ValueError, para que la interfaz los muestre con un messagebox.
"""
import os
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


def _ruta_bd():
    """Decide dónde guardar los datos para que no se borren al cerrar."""
    if os.environ.get("AULANET_BD"):                  # Docker
        return Path(os.environ["AULANET_BD"])
    if not getattr(sys, "frozen", False):             # python3 main.py
        return Path(__file__).with_name("BD_AulaNet.db")
    # Empaquetada con PyInstaller: __file__ apunta a una carpeta temporal,
    # así que se usa la carpeta de datos del usuario.
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA") or Path.home())
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path.home() / ".local" / "share"
    carpeta = base / "AulaNet"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / "BD_AulaNet.db"


# ============ PERSONALIZACIÓN ============
RUTA_BD = _ruta_bd()
# =========================================

# Si cambias alguna lista de valores permitidos, cámbiala en el CHECK de abajo
# y borra el archivo .db para que las tablas se creen de nuevo.
ESQUEMA = """
CREATE TABLE IF NOT EXISTS semestres (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    numero                  INTEGER NOT NULL UNIQUE
                            CHECK (typeof(numero) = 'integer' AND numero > 0),
    fecha_inicio            TEXT    NOT NULL,                     -- AAAA-MM-DD
    fecha_termino           TEXT    NOT NULL,
    es_trabajador_cuidador  INTEGER NOT NULL DEFAULT 0
                            CHECK (es_trabajador_cuidador IN (0, 1)),
    cerrado                 INTEGER NOT NULL DEFAULT 0 CHECK (cerrado IN (0, 1)),
    CHECK (fecha_termino > fecha_inicio)
);

-- solo puede haber un semestre activo (sin cerrar)
CREATE UNIQUE INDEX IF NOT EXISTS un_semestre_activo
    ON semestres (cerrado) WHERE cerrado = 0;

CREATE TABLE IF NOT EXISTS asignaturas (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre              TEXT    NOT NULL CHECK (length(trim(nombre)) > 0),
    tipo                TEXT    NOT NULL CHECK (tipo IN ('Lectiva', 'Practica')),
    modalidad           TEXT    NOT NULL
                        CHECK (modalidad IN ('Presencial', 'Semipresencial', 'Online')),
    horas_totales       INTEGER NOT NULL
                        CHECK (typeof(horas_totales) = 'integer' AND horas_totales > 0),
    horas_presenciales  INTEGER NOT NULL
                        CHECK (typeof(horas_presenciales) = 'integer'
                               AND horas_presenciales >= 0),
    CHECK (horas_presenciales <= horas_totales),
    -- solo las asignaturas online pueden tener 0 horas presenciales
    CHECK (modalidad = 'Online' OR horas_presenciales > 0)
);
-- Las columnas semestre_id y de resultado se agregan en crear_tablas(),
-- así sirven también para bases creadas con la versión anterior.

CREATE TABLE IF NOT EXISTS horario_asignatura (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    asignatura_id      INTEGER NOT NULL
                       REFERENCES asignaturas(id) ON DELETE CASCADE,
    dia_semana         TEXT    NOT NULL CHECK (dia_semana IN
                       ('Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado')),
    horas_pedagogicas  INTEGER NOT NULL
                       CHECK (typeof(horas_pedagogicas) = 'integer'
                              AND horas_pedagogicas > 0),
    UNIQUE (asignatura_id, dia_semana)          -- un bloque por día
);

CREATE TABLE IF NOT EXISTS registro_inasistencias (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    asignatura_id      INTEGER NOT NULL
                       REFERENCES asignaturas(id) ON DELETE CASCADE,
    fecha              TEXT    NOT NULL,        -- AAAA-MM-DD
    horas_descontadas  INTEGER NOT NULL
                       CHECK (typeof(horas_descontadas) = 'integer'
                              AND horas_descontadas > 0),
    UNIQUE (asignatura_id, fecha)               -- evita marcar dos veces la misma falta
);

CREATE TABLE IF NOT EXISTS evaluaciones (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    asignatura_id  INTEGER NOT NULL
                   REFERENCES asignaturas(id) ON DELETE CASCADE,
    nombre         TEXT    NOT NULL CHECK (length(trim(nombre)) > 0),
    tipo           TEXT    NOT NULL CHECK (tipo IN ('Parcial', 'Examen')),
    semana         INTEGER NOT NULL CHECK (typeof(semana) = 'integer' AND semana > 0),
    -- Parciales: sus ponderaciones suman 100 (lo valida logica.py). Examen: 25.
    ponderacion    REAL    NOT NULL CHECK (ponderacion > 0 AND ponderacion <= 100),
    nota           REAL    CHECK (nota IS NULL OR nota BETWEEN 1.0 AND 7.0)
);

-- máximo un examen por asignatura
CREATE UNIQUE INDEX IF NOT EXISTS un_examen_por_asignatura
    ON evaluaciones (asignatura_id) WHERE tipo = 'Examen';
"""


def _validar_fecha(fecha):
    """Devuelve la fecha como AAAA-MM-DD o lanza ValueError."""
    try:
        return datetime.strptime(fecha, "%Y-%m-%d").date().isoformat()
    except (TypeError, ValueError):
        raise ValueError(f"Fecha no válida: {fecha!r}. Usa el formato AAAA-MM-DD.")


# Columnas que se suman a 'asignaturas'
COLUMNAS_SEMESTRE = (
    "semestre_id INTEGER REFERENCES semestres(id) ON DELETE CASCADE",
    # Resultado que queda guardado al cerrar el semestre
    "nota_final REAL",
    "asistencia_final REAL",
    "estado_final TEXT CHECK (estado_final IN ('Aprobado', 'Reprobado', 'Incompleta'))",
)


class Conexion:
    def __init__(self, base_datos=RUTA_BD):
        self.__base_datos = str(base_datos)
        self.crear_tablas()

    # ---------- Conexión ----------
    def conectar_BD(self):
        """Abre una conexión con claves foráneas activas. Quien la pide, la cierra."""
        conn = sqlite3.connect(self.__base_datos)
        conn.row_factory = sqlite3.Row              # permite fila["nombre"]
        conn.execute("PRAGMA foreign_keys = ON")    # necesario para ON DELETE CASCADE
        return conn

    @contextmanager
    def _transaccion(self):
        """Guarda los cambios si todo sale bien, los deshace si algo falla y cierra."""
        conn = self.conectar_BD()
        try:
            with conn:
                yield conn
        except sqlite3.IntegrityError as error:
            raise ValueError(f"Datos no válidos: {error}") from error
        finally:
            conn.close()

    def _consultar(self, sql, params=()):
        with self._transaccion() as conn:
            return [dict(fila) for fila in conn.execute(sql, params)]

    def _modificar(self, sql, params, **dueno):
        """
        Ejecuta un UPDATE o DELETE y avisa si el registro no existe.
        'dueno' indica qué se modifica, para proteger los semestres cerrados.
        """
        with self._transaccion() as conn:
            self._exigir_abierto(conn, **dueno)
            if conn.execute(sql, params).rowcount == 0:
                raise ValueError("El registro no existe.")

    def crear_tablas(self):
        conn = self.conectar_BD()
        try:
            # Detecta una base creada con la versión anterior del proyecto
            columnas = [f["name"] for f in conn.execute("PRAGMA table_info(asignaturas)")]
            if columnas and "modalidad" not in columnas:
                raise RuntimeError(
                    f"{self.__base_datos} tiene la estructura antigua. "
                    "Cámbiale el nombre (como respaldo) y vuelve a ejecutar.")
            conn.executescript(ESQUEMA)
            actuales = [f["name"] for f in conn.execute("PRAGMA table_info(asignaturas)")]
            if "semestre_id" not in actuales:
                if columnas:                       # ya había datos: respaldo primero
                    self._respaldar(conn)
                for definicion in COLUMNAS_SEMESTRE:
                    conn.execute(f"ALTER TABLE asignaturas ADD COLUMN {definicion}")
            conn.commit()
        finally:
            conn.close()

    def _respaldar(self, conn):
        ruta = Path(self.__base_datos)
        copia = sqlite3.connect(ruta.with_name(f"{ruta.stem}_respaldo.db"))
        try:
            conn.backup(copia)
        finally:
            copia.close()

    # ---------- Semestres ----------
    def _datos_semestre(self, numero, inicio, termino, trab_cuid):
        inicio, termino = _validar_fecha(inicio), _validar_fecha(termino)
        if termino <= inicio:
            raise ValueError("La fecha de término debe ser posterior a la de inicio.")
        return (numero, inicio, termino, int(bool(trab_cuid)))

    def _exigir_numero_libre(self, conn, numero, id_propio=None):
        fila = conn.execute("SELECT id FROM semestres WHERE numero = ?", (numero,)).fetchone()
        if fila and fila["id"] != id_propio:
            raise ValueError(f"Ya existe el semestre número {numero}.")

    def crear_semestre(self, numero, inicio, termino, trab_cuid):
        """Crea el semestre activo. Las asignaturas sin semestre pasan a él."""
        datos = self._datos_semestre(numero, inicio, termino, trab_cuid)
        with self._transaccion() as conn:
            if conn.execute("SELECT 1 FROM semestres WHERE cerrado = 0").fetchone():
                raise ValueError("Ya hay un semestre activo. Ciérralo antes de crear otro.")
            self._exigir_numero_libre(conn, numero)
            nuevo = conn.execute(
                """INSERT INTO semestres
                   (numero, fecha_inicio, fecha_termino, es_trabajador_cuidador)
                   VALUES (?, ?, ?, ?)""", datos).lastrowid
            conn.execute("UPDATE asignaturas SET semestre_id = ? WHERE semestre_id IS NULL",
                         (nuevo,))
            return nuevo

    def actualizar_semestre(self, id_semestre, numero, inicio, termino, trab_cuid):
        datos = self._datos_semestre(numero, inicio, termino, trab_cuid)
        with self._transaccion() as conn:
            self._exigir_numero_libre(conn, numero, id_semestre)
            cursor = conn.execute(
                """UPDATE semestres SET numero = ?, fecha_inicio = ?, fecha_termino = ?,
                   es_trabajador_cuidador = ? WHERE id = ? AND cerrado = 0""",
                (*datos, id_semestre))
            if cursor.rowcount == 0:
                raise ValueError("Solo se puede editar el semestre activo.")

    def obtener_semestres(self):
        return self._consultar("SELECT * FROM semestres ORDER BY numero")

    def obtener_semestre(self, id_semestre):
        filas = self._consultar("SELECT * FROM semestres WHERE id = ?", (id_semestre,))
        return filas[0] if filas else None

    def obtener_semestre_activo(self):
        filas = self._consultar("SELECT * FROM semestres WHERE cerrado = 0")
        return filas[0] if filas else None

    def cerrar_semestre(self, id_semestre, resultados):
        """
        Guarda el resultado de cada asignatura y deja el semestre en solo lectura.
        resultados = [{"id", "nota_final", "asistencia_final", "estado_final"}, ...]
        """
        with self._transaccion() as conn:
            if conn.execute("UPDATE semestres SET cerrado = 1 WHERE id = ? AND cerrado = 0",
                            (id_semestre,)).rowcount == 0:
                raise ValueError("Ese semestre no está activo.")
            ids = {f["id"] for f in conn.execute(
                "SELECT id FROM asignaturas WHERE semestre_id = ?", (id_semestre,))}
            if ids != {r["id"] for r in resultados}:
                raise ValueError("Falta el resultado de alguna asignatura.")
            conn.executemany(
                """UPDATE asignaturas SET nota_final = :nota_final,
                   asistencia_final = :asistencia_final, estado_final = :estado_final
                   WHERE id = :id""", resultados)

    def reabrir_semestre(self, id_semestre):
        """Para corregir un cierre por error. Los resultados guardados se borran."""
        with self._transaccion() as conn:
            if conn.execute("SELECT 1 FROM semestres WHERE cerrado = 0").fetchone():
                raise ValueError("Primero cierra el semestre activo.")
            if conn.execute("UPDATE semestres SET cerrado = 0 WHERE id = ?",
                            (id_semestre,)).rowcount == 0:
                raise ValueError("El semestre no existe.")
            conn.execute("""UPDATE asignaturas SET nota_final = NULL,
                            asistencia_final = NULL, estado_final = NULL
                            WHERE semestre_id = ?""", (id_semestre,))

    def obtener_configuracion_anterior(self):
        """Datos de la versión sin semestres, para rellenar el primer formulario."""
        existe = self._consultar(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'configuracion'")
        filas = self._consultar("SELECT * FROM configuracion") if existe else []
        return filas[0] if filas else None

    def _exigir_abierto(self, conn, id_asig=None, tabla=None, id_registro=None):
        """Impide modificar algo que pertenece a un semestre cerrado."""
        if tabla:                           # buscar la asignatura de una falta o evaluación
            fila = conn.execute(f"SELECT asignatura_id FROM {tabla} WHERE id = ?",
                                (id_registro,)).fetchone()
            id_asig = fila["asignatura_id"] if fila else None
        if conn.execute(
                """SELECT 1 FROM asignaturas a JOIN semestres s ON s.id = a.semestre_id
                   WHERE a.id = ? AND s.cerrado = 1""", (id_asig,)).fetchone():
            raise ValueError("El semestre está cerrado: es de solo lectura.")

    # ---------- Asignaturas y horario ----------
    # datos   = {"nombre", "tipo", "modalidad", "horas_totales", "horas_presenciales"}
    # horario = [{"dia_semana": "Lunes", "horas_pedagogicas": 2}, ...]
    def agregar_asignatura(self, datos, horario):
        """La asignatura queda dentro del semestre activo."""
        with self._transaccion() as conn:
            activo = conn.execute("SELECT id FROM semestres WHERE cerrado = 0").fetchone()
            if activo is None:
                raise ValueError("Primero crea un semestre.")
            cursor = conn.execute(
                """INSERT INTO asignaturas
                   (nombre, tipo, modalidad, horas_totales, horas_presenciales, semestre_id)
                   VALUES (:nombre, :tipo, :modalidad, :horas_totales, :horas_presenciales,
                           :semestre_id)""",
                {**datos, "semestre_id": activo["id"]})
            self._insertar_horario(conn, cursor.lastrowid, horario)
            return cursor.lastrowid

    def actualizar_asignatura(self, id, datos, horario):
        """Reemplaza los datos y el horario. Las faltas ya registradas no cambian."""
        with self._transaccion() as conn:
            self._exigir_abierto(conn, id)
            cursor = conn.execute(
                """UPDATE asignaturas SET nombre = :nombre, tipo = :tipo,
                   modalidad = :modalidad, horas_totales = :horas_totales,
                   horas_presenciales = :horas_presenciales WHERE id = :id""",
                {**datos, "id": id})
            if cursor.rowcount == 0:
                raise ValueError("La asignatura no existe.")
            conn.execute("DELETE FROM horario_asignatura WHERE asignatura_id = ?", (id,))
            self._insertar_horario(conn, id, horario)

    def _insertar_horario(self, conn, id_asig, horario):
        conn.executemany(
            """INSERT INTO horario_asignatura (asignatura_id, dia_semana, horas_pedagogicas)
               VALUES (?, ?, ?)""",
            [(id_asig, b["dia_semana"], b["horas_pedagogicas"]) for b in horario])

    def eliminar_asignatura(self, id):
        """Borra también su horario, faltas y evaluaciones (cascada)."""
        self._modificar("DELETE FROM asignaturas WHERE id = ?", (id,), id_asig=id)

    def obtener_asignaturas(self, id_semestre):
        """Asignaturas de un semestre. Con None: las que aún no tienen semestre."""
        return self._consultar(
            "SELECT * FROM asignaturas WHERE semestre_id IS ? ORDER BY nombre", (id_semestre,))

    def obtener_horario_asignatura(self, id):
        return self._consultar(
            "SELECT * FROM horario_asignatura WHERE asignatura_id = ? ORDER BY id", (id,))

    # ---------- Inasistencias ----------
    def registrar_falta(self, id_asig, fecha, horas):
        with self._transaccion() as conn:
            self._exigir_abierto(conn, id_asig)
            return conn.execute(
                """INSERT INTO registro_inasistencias
                   (asignatura_id, fecha, horas_descontadas) VALUES (?, ?, ?)""",
                (id_asig, _validar_fecha(fecha), horas)).lastrowid

    def obtener_inasistencias(self, id_asig):
        return self._consultar(
            """SELECT * FROM registro_inasistencias
               WHERE asignatura_id = ? ORDER BY fecha DESC""", (id_asig,))

    def eliminar_falta(self, id_falta):
        self._modificar("DELETE FROM registro_inasistencias WHERE id = ?", (id_falta,),
                        tabla="registro_inasistencias", id_registro=id_falta)

    # ---------- Evaluaciones ----------
    # datos = {"nombre", "tipo", "semana", "ponderacion", "nota" (opcional)}
    def agregar_evaluacion(self, id_asig, datos):
        with self._transaccion() as conn:
            self._exigir_abierto(conn, id_asig)
            return conn.execute(
                """INSERT INTO evaluaciones
                   (asignatura_id, nombre, tipo, semana, ponderacion, nota)
                   VALUES (:asignatura_id, :nombre, :tipo, :semana, :ponderacion, :nota)""",
                {"nota": None, **datos, "asignatura_id": id_asig}).lastrowid

    def actualizar_evaluacion(self, id_eval, datos):
        """Si 'datos' no trae la clave 'nota', se conserva la nota guardada."""
        campo_nota = ", nota = :nota" if "nota" in datos else ""
        self._modificar(
            f"""UPDATE evaluaciones SET nombre = :nombre, tipo = :tipo,
                semana = :semana, ponderacion = :ponderacion{campo_nota}
                WHERE id = :id""",
            {**datos, "id": id_eval}, tabla="evaluaciones", id_registro=id_eval)

    def eliminar_evaluacion(self, id_eval):
        self._modificar("DELETE FROM evaluaciones WHERE id = ?", (id_eval,),
                        tabla="evaluaciones", id_registro=id_eval)

    def registrar_nota(self, id_eval, nota):
        """Usa nota=None para dejar la evaluación pendiente otra vez."""
        self._modificar("UPDATE evaluaciones SET nota = ? WHERE id = ?", (nota, id_eval),
                        tabla="evaluaciones", id_registro=id_eval)

    def obtener_evaluaciones(self, id_asig):
        return self._consultar(
            """SELECT * FROM evaluaciones
               WHERE asignatura_id = ? ORDER BY semana, id""", (id_asig,))


# ---------- Ejemplo: python3 Base_datos.py (usa una base temporal) ----------
if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as carpeta:
        db = Conexion(Path(carpeta) / "prueba.db")
        db.crear_semestre(1, "2026-08-10", "2026-12-24", False)

        ramo = db.agregar_asignatura(
            {"nombre": "Base de Datos", "tipo": "Lectiva", "modalidad": "Presencial",
             "horas_totales": 72, "horas_presenciales": 72},
            [{"dia_semana": "Lunes", "horas_pedagogicas": 2},
             {"dia_semana": "Miércoles", "horas_pedagogicas": 2}])

        db.registrar_falta(ramo, "2026-08-17", 2)
        prueba = db.agregar_evaluacion(
            ramo, {"nombre": "Prueba 1", "tipo": "Parcial", "semana": 4, "ponderacion": 30})
        db.registrar_nota(prueba, 5.5)

        print("Asignaturas :", db.obtener_asignaturas(db.obtener_semestre_activo()["id"]))
        print("Faltas      :", db.obtener_inasistencias(ramo))
        print("Evaluaciones:", db.obtener_evaluaciones(ramo))

        try:
            db.registrar_nota(prueba, 8.0)
        except ValueError as error:
            print("Rechazado correctamente:", error)