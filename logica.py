"""
Capa de lógica de AulaNet: reglas académicas (IP INACAP 2026).

No usa la interfaz ni la base de datos: recibe diccionarios y listas
(los mismos que entrega Conexion) y devuelve resultados.

    from logica import MotorAcademico
    motor = MotorAcademico()
"""
import math
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

# ============ PERSONALIZACIÓN ============
NOTA_APROBACION = 4.0
NOTA_EXIMICION = 5.0          # Art. 29: nota de presentación para eximirse
NOTA_RESCATE = 5.0            # Art. 34: aprobar con asistencia bajo el mínimo
PESO_PRESENTACION = "0.75"    # Art. 23
PESO_EXAMEN = "0.25"
MINIMO_TRAB_CUIDADOR = 50     # Art. 33 a), solo asignaturas presenciales
MARGEN_AMARILLO = 10          # puntos sobre el mínimo de asistencia
NOTA_ALERTA_ROJA = 6.0        # rojo si se necesita más que esto
DIAS_AVISO = 7                # aviso de evaluaciones próximas
# =========================================

# Valor de una "nota necesaria" cuando ni con un 7,0 se alcanza el objetivo.
INALCANZABLE = math.inf


def _regla(minimo, examen, eximir, rescate):
    return {"asistencia_min": minimo, "tiene_examen": examen,
            "puede_eximir": eximir, "tiene_rescate": rescate}


class MotorAcademico:
    # (tipo, modalidad): mínimo de asistencia, examen, eximición, rescate
    REGLAS_ASIGNATURA = {
        ("Lectiva", "Presencial"):      _regla(50, True, True, True),
        ("Practica", "Presencial"):     _regla(60, False, False, True),
        # POR CONFIRMAR con el docente: rescate en semipresenciales
        ("Lectiva", "Semipresencial"):  _regla(70, True, False, True),
        # POR CONFIRMAR con el docente: si tiene examen (hoy: no) y rescate
        ("Practica", "Semipresencial"): _regla(70, False, False, True),
        ("Lectiva", "Online"):          _regla(None, True, False, False),
        ("Practica", "Online"):         _regla(None, True, False, False),
    }

    # ---------- Utilidades ----------
    def redondear_inacap(self, val, dec=1):
        """Art. 25: desde 5 se aproxima hacia arriba (round() de Python no sirve)."""
        limpio = Decimal(str(round(float(val), 10)))   # quita errores tipo 4.5499999999
        return float(limpio.quantize(Decimal(1).scaleb(-dec), rounding=ROUND_HALF_UP))

    def calcular_fecha_semana(self, inicio, semana):
        """Primer día de la semana indicada. La semana 1 empieza en 'inicio'."""
        if isinstance(inicio, str):                    # la base entrega 'AAAA-MM-DD'
            inicio = date.fromisoformat(inicio)
        return inicio + timedelta(weeks=semana - 1)

    def validar_ponderaciones(self, evals):
        """True si las ponderaciones de los parciales suman 100."""
        total = sum(e["ponderacion"] for e in evals if e["tipo"] == "Parcial")
        return math.isclose(total, 100, abs_tol=0.001)

    def _ponderar(self, nota, peso):
        """nota x peso (peso entre 0 y 1), con dos decimales."""
        return self.redondear_inacap(Decimal(str(nota)) * Decimal(str(peso)), 2)

    def _nota_con_examen(self, presentacion, examen):
        return self.redondear_inacap(
            self._ponderar(presentacion, PESO_PRESENTACION)
            + self._ponderar(examen, PESO_EXAMEN), 1)

    def _nota_minima(self, calcular, objetivo):
        """Menor nota (1,0 a 7,0) con la que calcular(nota) llega al objetivo."""
        for decimas in range(10, 71):
            if calcular(decimas / 10) >= objetivo:
                return decimas / 10
        return INALCANZABLE

    # ---------- Asistencia ----------
    def evaluar_asistencia(self, asig, faltas, es_trab_cuid):
        regla = self.REGLAS_ASIGNATURA[(asig["tipo"], asig["modalidad"])]
        minimo = regla["asistencia_min"]
        if minimo is None:                             # online: no se exige
            return {"porcentaje": None, "horas_disponibles": None,
                    "bajo_minimo": False, "minimo": None}
        if es_trab_cuid and asig["modalidad"] == "Presencial":
            minimo = MINIMO_TRAB_CUIDADOR

        horas = asig["horas_presenciales"]
        faltadas = sum(f["horas_descontadas"] for f in faltas)
        disponibles = horas * (100 - minimo) // 100 - faltadas   # negativo = te pasaste
        return {"porcentaje": max(0, 100 * (horas - faltadas) / horas),
                "horas_disponibles": disponibles,
                "bajo_minimo": disponibles < 0,
                "minimo": minimo}

    # ---------- Notas ----------
    def evaluar_notas(self, asig, evals):
        """
        La ponderación que falte para completar 100 (aunque la evaluación aún
        no esté registrada) se considera pendiente.
        Las claves "nota_necesaria_*" valen None si no aplican o no queda nada
        pendiente, e INALCANZABLE si ni con 7,0 se logra.
        """
        regla = self.REGLAS_ASIGNATURA[(asig["tipo"], asig["modalidad"])]
        parciales = [e for e in evals if e["tipo"] == "Parcial"]
        total = sum(e["ponderacion"] for e in parciales)
        if total > 100.001:
            raise ValueError(f"Las ponderaciones de los parciales suman {total:g}%.")

        rendidas = [e for e in parciales if e["nota"] is not None]
        pesos_pendientes = [e["ponderacion"] for e in parciales if e["nota"] is None]
        if total < 99.999:
            pesos_pendientes.append(100 - total)       # lo que falta registrar

        examen = None
        if regla["tiene_examen"]:
            examen = next((e["nota"] for e in evals if e["tipo"] == "Examen"), None)

        def presentacion_si(x):
            """Nota de presentación si en todo lo pendiente se obtiene x."""
            suma = sum(self._ponderar(e["nota"], e["ponderacion"] / 100) for e in rendidas)
            suma += sum(self._ponderar(x, p / 100) for p in pesos_pendientes)
            return self.redondear_inacap(suma, 1)

        def final_si(x):
            presentacion = presentacion_si(x)
            if not regla["tiene_examen"]:
                return presentacion
            if regla["puede_eximir"] and presentacion >= NOTA_EXIMICION:
                return presentacion
            return self._nota_con_examen(presentacion, x if examen is None else examen)

        promedio = None
        if rendidas:
            peso = sum(e["ponderacion"] for e in rendidas)
            promedio = self.redondear_inacap(
                sum(e["nota"] * e["ponderacion"] for e in rendidas) / peso, 1)

        presentacion = None if pesos_pendientes else presentacion_si(None)
        eximido = (regla["puede_eximir"] and presentacion is not None
                   and presentacion >= NOTA_EXIMICION)

        falta_examen = regla["tiene_examen"] and examen is None and not eximido
        quedan = bool(pesos_pendientes) or falta_examen
        nota_final = None if quedan else final_si(None)

        aprobar = rescate = eximir = None
        if quedan:
            aprobar = self._nota_minima(final_si, NOTA_APROBACION)
            if regla["tiene_rescate"]:
                rescate = self._nota_minima(final_si, NOTA_RESCATE)
        if regla["puede_eximir"] and pesos_pendientes:
            eximir = self._nota_minima(presentacion_si, NOTA_EXIMICION)

        return {"promedio_actual": promedio, "nota_presentacion": presentacion,
                "nota_final": nota_final, "eximido": eximido,
                "nota_necesaria_aprobar": aprobar,
                "nota_necesaria_eximir": eximir,
                "nota_necesaria_rescate": rescate}

    # ---------- Semáforo ----------
    def evaluar_estado(self, asist, notas):
        """Recibe los resultados de evaluar_asistencia y evaluar_notas."""
        def resultado(estado, color, mensaje):
            return {"estado": estado, "color": color, "mensaje": mensaje}

        bajo = asist["bajo_minimo"]
        final = notas["nota_final"]
        promedio = notas["promedio_actual"]
        necesaria = notas["nota_necesaria_aprobar"]
        con_rescate = promedio is not None and promedio >= NOTA_RESCATE

        # 1. Semestre cerrado
        if final is not None:
            if final < NOTA_APROBACION:
                return resultado("Reprobado", "rojo", f"Nota final {final}.")
            if bajo and final < NOTA_RESCATE:
                return resultado("Reprobado", "rojo",
                                 f"Asistencia bajo el mínimo y nota final {final}.")
            return resultado("Aprobado", "verde", f"Nota final {final}.")

        # 2. En curso: de lo más grave a lo menos grave
        if necesaria == INALCANZABLE:
            return resultado("Reprobado", "rojo", "Ya no es posible llegar al 4,0.")
        if necesaria is not None and necesaria > NOTA_ALERTA_ROJA:
            return resultado("Rojo", "rojo", f"Necesitas un {necesaria} para aprobar.")
        if bajo and not con_rescate:
            return resultado("Rojo", "rojo", "Asistencia bajo el mínimo.")
        if bajo:
            return resultado("Amarillo", "amarillo",
                             "Asistencia bajo el mínimo: mantén nota final 5,0 o más.")
        if promedio is not None and promedio < NOTA_APROBACION:
            return resultado("Amarillo", "amarillo", f"Tu promedio parcial es {promedio}.")
        if (asist["minimo"] is not None
                and asist["porcentaje"] < asist["minimo"] + MARGEN_AMARILLO):
            return resultado("Amarillo", "amarillo", "Tu asistencia está cerca del mínimo.")
        return resultado("Verde", "verde", "Vas bien.")

    # ---------- Cierre de semestre ----------
    def resumen_cierre(self, asist, notas):
        """Resultado que se guarda al cerrar un semestre."""
        estado = self.evaluar_estado(asist, notas)["estado"]
        if notas["nota_final"] is None and estado != "Reprobado":
            estado = "Incompleta"                      # quedaron notas pendientes
        porcentaje = asist["porcentaje"]
        if porcentaje is not None:
            porcentaje = math.floor(porcentaje * 10) / 10
        return {"nota_final": notas["nota_final"], "asistencia_final": porcentaje,
                "estado_final": estado}

    # ---------- Recordatorios ----------
    def verificar_alertas_eval(self, inicio, evals, hoy):
        """
        Evaluaciones sin nota que comienzan dentro de DIAS_AVISO días, o cuya
        semana está en curso (dias entre -6 y 0).
        """
        if inicio is None:                             # semestre sin configurar
            return []
        alertas = []
        for e in evals:
            if e["nota"] is not None:
                continue
            fecha = self.calcular_fecha_semana(inicio, e["semana"])
            dias = (fecha - hoy).days
            if -6 <= dias <= DIAS_AVISO:
                alertas.append({**e, "fecha": fecha, "dias": dias})
        return sorted(alertas, key=lambda a: a["fecha"])


# ---------- Ejemplo: python3 logica.py ----------
if __name__ == "__main__":
    motor = MotorAcademico()
    ramo = {"tipo": "Practica", "modalidad": "Presencial", "horas_presenciales": 72}
    evaluaciones = [
        {"tipo": "Parcial", "semana": 4, "ponderacion": 30, "nota": 3.5},
        {"tipo": "Parcial", "semana": 9, "ponderacion": 30, "nota": 4.0},
        {"tipo": "Parcial", "semana": 15, "ponderacion": 40, "nota": None},
    ]
    faltas = [{"horas_descontadas": 4}]

    asistencia = motor.evaluar_asistencia(ramo, faltas, es_trab_cuid=False)
    notas = motor.evaluar_notas(ramo, evaluaciones)
    print("Asistencia:", asistencia)
    print("Notas     :", notas)
    print("Estado    :", motor.evaluar_estado(asistencia, notas))
    # Esperado: nota_necesaria_aprobar = 4.3
