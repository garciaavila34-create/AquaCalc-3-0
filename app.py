"""AquaCalc 3.0 — Plataforma multiusuario de análisis de aguas residuales."""
from __future__ import annotations

import html
import json
from datetime import date
from io import StringIO

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from auth import validar_password
from calculos import PARAMETROS, EJEMPLO, calcular_analisis, convertir_caudal
from database import (
    inicializar_db, es_sqlite, crear_usuario, iniciar_sesion, cambiar_password,
    crear_proyecto, listar_proyectos, actualizar_proyecto, eliminar_proyecto,
    guardar_analisis, listar_analisis, obtener_analisis, eliminar_analisis,
)

st.set_page_config(
    page_title="AquaCalc 3.0 | Plataforma de análisis",
    page_icon="💧", layout="wide", initial_sidebar_state="expanded",
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stApp { font-family: 'DM Sans', system-ui, sans-serif; }
.stApp { background: #f4f7fc; color: #172842; }
.block-container { max-width: 1330px; padding-top: 2rem; padding-bottom: 3rem; }
section[data-testid="stSidebar"] { background: #0d1933; border-right: 1px solid #182d50; }
section[data-testid="stSidebar"] h1, section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3, section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] label, section[data-testid="stSidebar"] small { color: #e5eefc !important; }
section[data-testid="stSidebar"] [data-testid="stRadio"] label { border-radius: 12px; }
section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background: #1c3153; }
section[data-testid="stSidebar"] [data-testid="stRadio"] label p { color: #edf5ff !important; }
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] { color: #e5eefc; }
section[data-testid="stSidebar"] .stButton button { background: #1b2d4d; color: white; border: 1px solid #365071; }
h1, h2, h3 { color: #132441 !important; letter-spacing: -.025em; }
[data-testid="stMetric"] { background: white; padding: 19px 20px; border: 1px solid #e4ebf6;
 border-radius: 16px; box-shadow: 0 7px 26px rgba(25,53,94,.045); }
[data-testid="stMetricLabel"] p { color: #60728e !important; font-weight: 600; }
[data-testid="stMetricValue"] { color: #132441 !important; }
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
 background: linear-gradient(100deg,#2563eb,#0891b2); border: none; color: white;
 border-radius: 11px; font-weight: 700; }
.stButton button, .stFormSubmitButton button, .stDownloadButton button { border-radius: 11px; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 18px; }
.hero { background: linear-gradient(115deg,#10244c 0%,#155e87 66%,#0b9a9b 100%);
 border-radius: 22px; color: #fff; padding: 30px 34px; margin: 2px 0 24px;
 box-shadow: 0 16px 32px rgba(21,69,121,.13); }
.hero h1 { color: white !important; margin: 0 0 7px; font-size: 2.25rem; }
.hero p { color: #d9f3ff; margin: 0; font-size: 1rem; }
.eyebrow { text-transform: uppercase; font-size: .78rem; font-weight: 800;
 letter-spacing: .14em; color: #38bdf8; margin-bottom: 6px; }
.badge { display: inline-block; padding: 5px 11px; border-radius: 999px; background: #d9f8ee;
 color: #076f61; font-size: .8rem; font-weight: 700; }
.soft { color: #60728e; font-size: .96rem; }
.footnote { padding: 13px 18px; background: #eaf3ff; border-left: 4px solid #38bdf8;
 border-radius: 10px; font-size: .91rem; color: #315172; margin-top: 22px; }
hr { border-color: #e1e9f5 !important; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def preparar():
    inicializar_db()
    return True


try:
    preparar()
except Exception as exc:
    st.error("No se pudo conectar con la base de datos. Revisa DATABASE_URL y las dependencias.")
    st.code(str(exc))
    st.stop()


def cabecera(titulo: str, subtitulo: str):
    st.markdown(
        f'<div class="hero"><div class="eyebrow">AquaCalc · Workspace</div>'
        f'<h1>{html.escape(titulo)}</h1><p>{html.escape(subtitulo)}</p></div>',
        unsafe_allow_html=True,
    )


def pie_tecnico():
    st.markdown(
        '<div class="footnote">🧪 <b>Alcance técnico:</b> los resultados se calculan a partir de '
        'concentraciones proporcionadas por el usuario. AquaCalc no mide contaminantes, '
        'no valida mediciones y no determina cumplimiento normativo. '
        'Se supone que el caudal de entrada y salida es el mismo.</div>',
        unsafe_allow_html=True,
    )


def tabla_resultados(registros: list[dict]) -> pd.DataFrame:
    filas = []
    for r in registros:
        filas.append({
            "Parámetro": r["parametro"],
            "Entrada (mg/L)": r["entrada_mg_l"],
            "Salida (mg/L)": r["salida_mg_l"],
            "Carga entrada (kg/día)": r["carga_entrada_kg_dia"],
            "Carga salida (kg/día)": r["carga_salida_kg_dia"],
            "Carga removida (kg/día)": r["carga_removida_kg_dia"],
            "Eficiencia (%)": r["eficiencia_pct"],
            "Interpretación": r["estado"],
        })
    return pd.DataFrame(filas)


def datos_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False, float_format="%.6f").encode("utf-8-sig")


def grafica_resultados(registros: list[dict]):
    nombres = [r["parametro"] for r in registros]
    fig = go.Figure()
    fig.add_bar(name="Entrada", x=nombres, y=[r["carga_entrada_kg_dia"] for r in registros], marker_color="#2563eb")
    fig.add_bar(name="Salida", x=nombres, y=[r["carga_salida_kg_dia"] for r in registros], marker_color="#06b6d4")
    fig.update_layout(
        barmode="group", title="Comparación de cargas contaminantes",
        yaxis_title="Carga (kg/día)", xaxis_title="", height=410,
        plot_bgcolor="white", paper_bgcolor="rgba(0,0,0,0)",
        font={"family": "DM Sans, sans-serif", "color": "#344861"},
        margin={"l": 25, "r": 15, "t": 60, "b": 75},
        legend={"orientation": "h", "y": 1.15, "x": 0},
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def mostrar_detalle(usuario_id: int, analisis_id: int):
    registro = obtener_analisis(usuario_id, analisis_id)
    if not registro:
        st.error("Análisis no encontrado o sin autorización.")
        return
    proyectos = {p["id"]: p["nombre"] for p in listar_proyectos(usuario_id)}
    resultados = json.loads(registro["resultados_json"])
    st.markdown(f"### 🧾 Análisis #{registro['id']} · {html.escape(registro['codigo_muestra'])}")
    st.caption(
        f"Proyecto: {proyectos.get(registro['proyecto_id'], '—')} · "
        f"Muestreo: {registro['fecha_muestreo']} · "
        f"Caudal: {float(registro['caudal_m3_dia']):,.3f} m³/día · "
        f"Registrado (UTC): {registro['creado_en'][:19].replace('T', ' ')}"
    )
    a, b, c = st.columns(3)
    a.metric("Parámetros analizados", len(resultados))
    b.metric("Caudal evaluado", f"{float(registro['caudal_m3_dia']):,.2f} m³/día")
    c.metric("Indicadores con reducción", f"{sum(r['eficiencia_pct'] is not None and r['eficiencia_pct'] > 0 for r in resultados)}/{len(resultados)}")
    df = tabla_resultados(resultados)
    st.dataframe(df, use_container_width=True, hide_index=True,
                 column_config={"Eficiencia (%)": st.column_config.NumberColumn(format="%.2f%%")})
    grafica_resultados(resultados)
    st.download_button("⬇️ Descargar resultados CSV", datos_csv(df),
                       file_name=f"AquaCalc3_analisis_{analisis_id}.csv", mime="text/csv",
                       key=f"csv_analisis_{analisis_id}")
    if registro["notas"]:
        st.info(f"Notas: {registro['notas']}")
    if any(r["eficiencia_pct"] is None or r["eficiencia_pct"] < 0 for r in resultados):
        st.warning("Atención: existe una eficiencia no definida o un incremento de concentración en la salida.")


def acceso():
    st.markdown('<div style="max-width:680px;margin:auto">', unsafe_allow_html=True)
    cabecera("Bienvenido a AquaCalc 3.0", "Tu espacio para proyectos y análisis de aguas residuales")
    st.markdown("### 🔐 Accede a tu espacio")
    ingreso, registro = st.tabs(["Iniciar sesión", "Crear cuenta"])
    with ingreso:
        with st.form("form_login"):
            correo = st.text_input("Correo electrónico", placeholder="tu@correo.com")
            clave = st.text_input("Contraseña", type="password")
            submit = st.form_submit_button("Entrar a AquaCalc", type="primary", use_container_width=True)
        if submit:
            usuario = iniciar_sesion(correo, clave)
            if usuario:
                st.session_state["usuario"] = usuario
                st.rerun()
            else:
                st.error("Credenciales incorrectas o cuenta bloqueada temporalmente tras varios intentos.")
    with registro:
        with st.form("form_registro"):
            nombre = st.text_input("Nombre", placeholder="Nombre completo")
            correo_nuevo = st.text_input("Correo electrónico", placeholder="tu@correo.com", key="reg_email")
            clave_nueva = st.text_input("Contraseña (mínimo 10 caracteres)", type="password", key="reg_pw")
            confirmar = st.text_input("Confirmar contraseña", type="password", key="reg_confirm")
            submit_reg = st.form_submit_button("Crear mi cuenta", type="primary", use_container_width=True)
        if submit_reg:
            if clave_nueva != confirmar:
                st.error("Las contraseñas no coinciden.")
            else:
                try:
                    usuario = crear_usuario(nombre, correo_nuevo, clave_nueva)
                    st.session_state["usuario"] = usuario
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
    if es_sqlite():
        st.warning("Modo de prueba: la base de datos SQLite local NO garantiza persistencia en despliegues de Replit. Configura DATABASE_URL con PostgreSQL antes de admitir usuarios reales.")
    st.caption("Prototipo educativo: sin verificación de correo, recuperación automática de contraseña ni sesiones persistentes.")
    st.markdown("</div>", unsafe_allow_html=True)
    pie_tecnico()


def resumen(usuario: dict):
    nombre = usuario["nombre"].split()[0]
    cabecera(f"Hola, {nombre} 👋", "Tu centro de control de proyectos, muestras y resultados")
    proyectos = listar_proyectos(usuario["id"])
    historial = listar_analisis(usuario["id"])
    pmap = {p["id"]: p["nombre"] for p in proyectos}
    a, b, c = st.columns(3)
    a.metric("📁 Mis proyectos", len(proyectos))
    b.metric("🧪 Análisis guardados", len(historial))
    c.metric("🗓️ Último análisis", historial[0]["fecha_muestreo"] if historial else "Sin registros")
    st.markdown("### Actividad reciente")
    if not historial:
        st.info("Todavía no hay análisis. Crea un proyecto y después registra tu primera muestra.")
    else:
        filas = [{"ID": r["id"], "Proyecto": pmap.get(r["proyecto_id"], "—"),
                  "Muestra": r["codigo_muestra"], "Fecha de muestreo": r["fecha_muestreo"],
                  "Parámetros": len(json.loads(r["resultados_json"]))} for r in historial[:8]]
        st.dataframe(pd.DataFrame(filas), use_container_width=True, hide_index=True)
        ids = [r["id"] for r in historial[:8]]
        elegido = st.selectbox("Consultar análisis reciente", ids, format_func=lambda x: f"Análisis #{x}")
        with st.expander("Ver resultados del análisis seleccionado"):
            mostrar_detalle(usuario["id"], elegido)
    st.markdown("### ¿Qué puedes hacer en AquaCalc?")
    col1, col2, col3 = st.columns(3)
    with col1, st.container(border=True):
        st.markdown("**📁 Proyectos**")
        st.write("Organiza plantas, investigaciones y sitios de muestreo por separado.")
    with col2, st.container(border=True):
        st.markdown("**🧮 Nuevo análisis**")
        st.write("Calcula cargas contaminantes y porcentajes de remoción.")
    with col3, st.container(border=True):
        st.markdown("**🕒 Historial**")
        st.write("Consulta y exporta tus resultados guardados.")
    pie_tecnico()


def pagina_proyectos(usuario: dict):
    cabecera("Mis proyectos", "Cada proyecto reúne sus propias muestras y cálculos")
    with st.container(border=True):
        st.markdown("### ➕ Crear un proyecto")
        with st.form("nuevo_proyecto", clear_on_submit=True):
            nombre = st.text_input("Nombre del proyecto", placeholder="Ej. Planta piloto de lodos activados")
            ubicacion = st.text_input("Ubicación (opcional)", placeholder="Ej. Laboratorio universitario")
            descripcion = st.text_area("Descripción (opcional)", height=85)
            crear = st.form_submit_button("Crear proyecto", type="primary")
        if crear:
            try:
                crear_proyecto(usuario["id"], nombre, descripcion, ubicacion)
                st.success("Proyecto creado correctamente.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    proyectos = listar_proyectos(usuario["id"])
    st.markdown("### 📁 Proyectos registrados")
    if not proyectos:
        st.info("Crea tu primer proyecto para comenzar.")
        return
    resumen_df = pd.DataFrame([{
        "ID": p["id"], "Proyecto": p["nombre"], "Ubicación": p["ubicacion"],
        "Descripción": p["descripcion"], "Creado (UTC)": p["creado_en"][:10],
    } for p in proyectos])
    st.dataframe(resumen_df, use_container_width=True, hide_index=True)
    pmap = {p["id"]: p for p in proyectos}
    elegido = st.selectbox("Seleccionar proyecto para editar", list(pmap),
                           format_func=lambda i: f"{pmap[i]['nombre']} · #{i}")
    p = pmap[elegido]
    with st.expander("✏️ Editar proyecto"):
        with st.form(f"editar_proyecto_{elegido}"):
            n = st.text_input("Nombre", value=p["nombre"], key=f"pn_{elegido}")
            u = st.text_input("Ubicación", value=p["ubicacion"], key=f"pu_{elegido}")
            d = st.text_area("Descripción", value=p["descripcion"], key=f"pd_{elegido}")
            guardar = st.form_submit_button("Guardar cambios", type="primary")
        if guardar:
            try:
                actualizar_proyecto(usuario["id"], elegido, n, d, u)
                st.success("Proyecto actualizado.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    with st.expander("🗑️ Eliminar proyecto"):
        st.error("Eliminar un proyecto borra también TODOS sus análisis. Esta acción no se puede deshacer.")
        with st.form(f"borrar_proyecto_{elegido}"):
            confirmar = st.checkbox("Confirmo que deseo eliminar este proyecto y su historial")
            borrar = st.form_submit_button("Eliminar definitivamente")
        if borrar:
            if confirmar:
                eliminar_proyecto(usuario["id"], elegido)
                st.success("Proyecto eliminado.")
                st.rerun()
            else:
                st.warning("Marca la casilla de confirmación.")


def pagina_calculadora(usuario: dict):
    cabecera("Nuevo análisis", "Ingresa concentraciones y guarda automáticamente el cálculo en tu historial")
    proyectos = listar_proyectos(usuario["id"])
    if not proyectos:
        st.warning("Primero crea un proyecto en el apartado «Mis proyectos».")
        return
    pmap = {p["id"]: p["nombre"] for p in proyectos}
    proyecto_id = st.selectbox("📁 Proyecto de destino", list(pmap), format_func=lambda x: pmap[x])
    demo = st.checkbox("Usar datos ficticios de demostración (no son mediciones reales)", value=False)
    if demo:
        st.info("Datos de ejemplo activados. No los presentes como resultados experimentales.")
    with st.form("form_analisis"):
        st.markdown("### 1. Datos de la muestra")
        a, b, c = st.columns(3)
        with a:
            codigo = st.text_input("Código de muestra", value="M-001" if demo else "", placeholder="M-001")
            sitio = st.text_input("Planta / sitio de muestreo", value="Planta piloto" if demo else "")
        with b:
            fecha = st.date_input("Fecha de muestreo", value=date.today())
            origen = st.selectbox("Origen del agua", ["Municipal", "Industrial", "Agroindustrial", "Otro"])
        with c:
            unidad = st.selectbox("Unidad del caudal", ["m³/día", "L/s", "m³/h"])
            caudal = st.number_input("Caudal promedio", min_value=0.000001,
                                     value=100.0 if demo else 1.0, format="%.4f",
                                     key=f"q_{int(demo)}")
        st.markdown("### 2. Parámetros y concentraciones")
        seleccionados = st.multiselect("Contaminantes e indicadores (mg/L)", list(PARAMETROS),
                                      default=["dbo5", "dqo", "sst", "nt", "pt"],
                                      format_func=lambda k: PARAMETROS[k])
        entradas: dict[str, tuple[float, float]] = {}
        for clave in seleccionados:
            st.markdown(f"**{PARAMETROS[clave]}**")
            a, b = st.columns(2)
            ej_entrada, ej_salida = EJEMPLO[clave] if demo else (0.0, 0.0)
            with a:
                cin = st.number_input("Entrada (mg/L)", min_value=0.0, value=ej_entrada,
                                      step=1.0, format="%.3f", key=f"ci_{proyecto_id}_{clave}_{int(demo)}")
            with b:
                cout = st.number_input("Salida (mg/L)", min_value=0.0, value=ej_salida,
                                       step=1.0, format="%.3f", key=f"co_{proyecto_id}_{clave}_{int(demo)}")
            entradas[clave] = (cin, cout)
        notas = st.text_area("Observaciones (opcional)", placeholder="Condiciones del muestreo, equipo, método, etc.")
        guardar = st.form_submit_button("🧮 Calcular y guardar en historial", type="primary", use_container_width=True)
    if guardar:
        if not codigo.strip():
            st.error("Introduce un código de muestra.")
        elif not seleccionados:
            st.error("Selecciona al menos un parámetro.")
        else:
            try:
                q_dia = convertir_caudal(caudal, unidad)
                resultados = calcular_analisis(entradas, q_dia)
                analisis_id = guardar_analisis(
                    usuario["id"], proyecto_id, codigo_muestra=codigo,
                    fecha_muestreo=fecha.isoformat(), origen=origen, sitio=sitio,
                    caudal_m3_dia=q_dia, notas=notas, resultados=resultados,
                )
                st.session_state["ultimo_analisis"] = analisis_id
                st.success(f"¡Análisis #{analisis_id} calculado y guardado correctamente!")
            except (ValueError, PermissionError) as exc:
                st.error(str(exc))
    if st.session_state.get("ultimo_analisis"):
        st.divider()
        mostrar_detalle(usuario["id"], st.session_state["ultimo_analisis"])
    pie_tecnico()


def pagina_historial(usuario: dict):
    cabecera("Historial de análisis", "Consulta, compara y descarga tus cálculos anteriores")
    proyectos = listar_proyectos(usuario["id"])
    pmap = {p["id"]: p["nombre"] for p in proyectos}
    a, b = st.columns([1, 2])
    with a:
        p = st.selectbox("Filtrar por proyecto", [None] + list(pmap),
                         format_func=lambda x: "Todos mis proyectos" if x is None else pmap[x])
    with b:
        buscar = st.text_input("Buscar código de muestra", placeholder="Ej. M-001")
    historial = listar_analisis(usuario["id"], proyecto_id=p, limite=1000)
    if buscar.strip():
        historial = [r for r in historial if buscar.casefold().strip() in r["codigo_muestra"].casefold()]
    if not historial:
        st.info("No hay análisis que coincidan con estos filtros.")
        return
    filas = [{
        "ID": r["id"], "Proyecto": pmap.get(r["proyecto_id"], "—"),
        "Muestra": r["codigo_muestra"], "Fecha": r["fecha_muestreo"],
        "Caudal (m³/día)": float(r["caudal_m3_dia"]),
        "N.º parámetros": len(json.loads(r["resultados_json"])),
        "Guardado (UTC)": r["creado_en"][:19].replace("T", " "),
    } for r in historial]
    st.markdown(f"### 🕒 Resultados encontrados: {len(historial)}")
    st.dataframe(pd.DataFrame(filas), use_container_width=True, hide_index=True)
    exportar = []
    for registro in historial:
        for fila in json.loads(registro["resultados_json"]):
            exportar.append({
                "ID análisis": registro["id"], "Proyecto": pmap.get(registro["proyecto_id"], "—"),
                "Muestra": registro["codigo_muestra"], "Fecha": registro["fecha_muestreo"],
                "Caudal (m³/día)": float(registro["caudal_m3_dia"]),
                **tabla_resultados([fila]).iloc[0].to_dict(),
            })
    st.download_button("⬇️ Exportar historial filtrado (CSV)", datos_csv(pd.DataFrame(exportar)),
                       file_name="AquaCalc3_historial.csv", mime="text/csv")
    st.markdown("### 🔎 Detalle de un análisis")
    ids = [r["id"] for r in historial]
    elegido = st.selectbox("Seleccionar análisis", ids,
                           format_func=lambda x: f"#{x} · {next(r['codigo_muestra'] for r in historial if r['id'] == x)}")
    mostrar_detalle(usuario["id"], elegido)
    with st.expander("🗑️ Eliminar este análisis"):
        with st.form(f"borrar_analisis_{elegido}"):
            confirmar = st.checkbox("Confirmo que deseo borrar este análisis")
            borrar = st.form_submit_button("Eliminar análisis")
        if borrar:
            if confirmar:
                eliminar_analisis(usuario["id"], elegido)
                if st.session_state.get("ultimo_analisis") == elegido:
                    st.session_state.pop("ultimo_analisis", None)
                st.rerun()
            else:
                st.warning("Confirma antes de eliminar.")
    pie_tecnico()


def pagina_cuenta(usuario: dict):
    cabecera("Mi cuenta", "Consulta tu perfil y actualiza tu contraseña")
    with st.container(border=True):
        st.markdown(f"**Nombre:** {html.escape(usuario['nombre'])}")
        st.markdown(f"**Correo:** {html.escape(usuario['email'])}")
        st.markdown(f"**Identificador de usuario:** {usuario['id']}")
    st.markdown("### 🔑 Cambiar contraseña")
    with st.form("cambiar_password"):
        actual = st.text_input("Contraseña actual", type="password")
        nueva = st.text_input("Nueva contraseña (10 caracteres como mínimo)", type="password")
        repetir = st.text_input("Repetir nueva contraseña", type="password")
        enviar = st.form_submit_button("Actualizar contraseña", type="primary")
    if enviar:
        if nueva != repetir:
            st.error("Las nuevas contraseñas no coinciden.")
        else:
            try:
                validar_password(nueva)
                cambiar_password(usuario["id"], actual, nueva)
                st.success("Contraseña actualizada correctamente.")
            except ValueError as exc:
                st.error(str(exc))
    st.info("Versión 3.0 educativa. Para usuarios reales en internet, se recomienda un proveedor de autenticación con verificación de correo, recuperación de contraseña y protección adicional.")


usuario = st.session_state.get("usuario")
if not usuario:
    acceso()
    st.stop()

with st.sidebar:
    st.markdown("## 💧 AquaCalc **3.0**")
    st.caption("WORKSPACE · AGUAS RESIDUALES")
    st.divider()
    st.markdown(f"**👤 {html.escape(usuario['nombre'])}**")
    st.caption(usuario["email"])
    st.divider()
    navegacion = st.radio("Navegación", ["🏠 Resumen", "📁 Mis proyectos", "🧪 Nuevo análisis", "🕒 Historial", "⚙️ Mi cuenta"],
                          label_visibility="collapsed")
    st.divider()
    if st.button("🚪 Cerrar sesión", use_container_width=True):
        st.session_state.clear()
        st.rerun()
    if es_sqlite():
        st.warning("SQLite local: datos no garantizados en Replit publicado.")
    st.caption("AquaCalc 3.0 · Prototipo educativo")

if navegacion == "🏠 Resumen":
    resumen(usuario)
elif navegacion == "📁 Mis proyectos":
    pagina_proyectos(usuario)
elif navegacion == "🧪 Nuevo análisis":
    pagina_calculadora(usuario)
elif navegacion == "🕒 Historial":
    pagina_historial(usuario)
else:
    pagina_cuenta(usuario)
