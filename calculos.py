"""Motor de cálculo de AquaCalc 3.0.

IMPORTANTE: calcula a partir de mediciones suministradas; no detecta contaminantes
ni determina cumplimiento normativo.
"""
from __future__ import annotations

import math
from typing import Any

PARAMETROS = {
    "dbo5": "DBO₅",
    "dqo": "DQO",
    "sst": "Sólidos suspendidos totales (SST)",
    "nt": "Nitrógeno total",
    "pt": "Fósforo total",
    "grasas": "Grasas y aceites",
}

EJEMPLO = {
    "dbo5": (180.0, 35.0),
    "dqo": (420.0, 120.0),
    "sst": (160.0, 40.0),
    "nt": (35.0, 15.0),
    "pt": (8.0, 3.0),
    "grasas": (25.0, 5.0),
}


def convertir_caudal(valor: float, unidad: str) -> float:
    """Convierte un caudal a m³/día."""
    if not math.isfinite(valor) or valor <= 0:
        raise ValueError("El caudal debe ser un número positivo y finito.")
    factores = {"m³/día": 1.0, "L/s": 86.4, "m³/h": 24.0}
    if unidad not in factores:
        raise ValueError("Unidad de caudal no reconocida.")
    return valor * factores[unidad]


def calcular_parametro(clave: str, entrada: float, salida: float, caudal_m3_dia: float) -> dict[str, Any]:
    """Calcula cargas (kg/día) y eficiencia de remoción (%).

    Se asume Q_entrada = Q_salida. Si entrada=0, la eficiencia es indefinida.
    Una eficiencia negativa significa incremento de concentración.
    """
    if clave not in PARAMETROS:
        raise ValueError(f"Parámetro desconocido: {clave}")
    if not all(math.isfinite(x) for x in (entrada, salida, caudal_m3_dia)):
        raise ValueError("Los datos deben ser finitos.")
    if entrada < 0 or salida < 0 or caudal_m3_dia <= 0:
        raise ValueError("Las concentraciones deben ser ≥ 0 y el caudal > 0.")

    carga_entrada = entrada * caudal_m3_dia / 1000.0
    carga_salida = salida * caudal_m3_dia / 1000.0
    carga_removida = carga_entrada - carga_salida
    eficiencia = (entrada - salida) / entrada * 100.0 if entrada > 0 else None
    estado = (
        "Eficiencia no definida (entrada = 0)" if eficiencia is None else
        "Aumento en la salida" if salida > entrada else
        "Sin cambio" if salida == entrada else
        "Remoción"
    )
    return {
        "clave": clave,
        "parametro": PARAMETROS[clave],
        "entrada_mg_l": float(entrada),
        "salida_mg_l": float(salida),
        "carga_entrada_kg_dia": carga_entrada,
        "carga_salida_kg_dia": carga_salida,
        "carga_removida_kg_dia": carga_removida,
        "eficiencia_pct": eficiencia,
        "estado": estado,
    }


def calcular_analisis(concentraciones: dict[str, tuple[float, float]], caudal_m3_dia: float) -> list[dict[str, Any]]:
    if not concentraciones:
        raise ValueError("Selecciona al menos un parámetro.")
    return [calcular_parametro(k, vals[0], vals[1], caudal_m3_dia) for k, vals in concentraciones.items()]
