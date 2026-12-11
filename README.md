# 💧 AquaCalc 3.0 — Workspace de aguas residuales

**Versión 3.0 educativa (MVP)**, desarrollada con Python, Streamlit, SQLAlchemy y Plotly.

## ¿Qué incluye?

- Registro e inicio de sesión mediante correo y contraseña.
- Contraseñas con hash PBKDF2-HMAC-SHA256, sal aleatoria y bloqueo temporal por intentos fallidos.
- Proyectos independientes para cada usuario (crear, editar y eliminar).
- Cálculo de DBO₅, DQO, SST, nitrógeno total, fósforo total y grasas/aceites.
- Historial **guardado automáticamente** al presionar «Calcular y guardar en historial».
- Resultados, gráficas, búsqueda y exportación CSV.
- Interfaz renovada, con panel, menú lateral y formularios sencillos.
- Control de propiedad en cada operación de proyectos y análisis.

## 1. Ejecutar en tu computadora (Windows)

1. Descomprime `AquaCalc_3_0.zip` en una carpeta nueva. **No reemplaces AquaCalc 2.0.**
2. **Forma sencilla:** haz doble clic en `INICIAR_AQUACALC3.bat` (requiere Python e internet la primera vez).
3. **Forma manual:** abre PowerShell dentro de la carpeta `AquaCalc_3_0` y ejecuta:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

4. Abre la dirección local que aparezca en la terminal (habitualmente `http://localhost:5000`).
5. Registra una cuenta de prueba, crea un proyecto, calcula y consulta el historial.

## 2. Importar en Replit

1. Crea **otro proyecto** en Replit para la versión 3.0. Conserva AquaCalc 2.0 como respaldo.
2. Sube el ZIP del proyecto (sin carpetas `.venv` ni `data`).
3. Comprueba que estén `app.py`, `calculos.py`, `database.py`, `auth.py`, `requirements.txt` y `.streamlit/config.toml`.
4. Configura el comando de inicio:

```bash
python -m streamlit run app.py --server.address=0.0.0.0 --server.port=5000 --server.headless=true
```

5. Configura un servicio de **PostgreSQL persistente** antes de publicar y añade la cadena de conexión en los **Secrets** de Replit con el nombre exacto `DATABASE_URL`.
6. Prueba el inicio de sesión, creación de proyecto, cálculos y recuperación de historial después de reiniciar el servicio.
7. Publica la **nueva** aplicación cuando hayas comprobado la persistencia. Los costos y condiciones de alojamiento dependen del plan vigente de Replit.

### IMPORTANTE: la base de datos

- Si `DATABASE_URL` no está definida, se usa SQLite en `data/aquacalc3.db` para **desarrollo local**.
- **No uses SQLite local para conservar datos de usuarios en una publicación de Replit:** el almacenamiento del contenedor desplegado puede reiniciarse o perderse al republicar. Que una prueba funcione NO garantiza persistencia.
- Las cuentas y proyectos creados en SQLite local no se transfieren automáticamente a PostgreSQL. Para migrarlos se necesita una migración de datos.
- Usa PostgreSQL administrado (por ejemplo, la base persistente de tu plataforma o un proveedor externo). Guarda la URL en Secrets; **nunca** la escribas en el código ni la compartas por chat o capturas.
- Haz respaldos periódicos de la base de datos.

## 3. Verificar cálculos con el ejemplo

Introduce un caudal de `100 m³/día` y:

| Parámetro | Entrada (mg/L) | Salida (mg/L) | Carga entrada (kg/día) | Carga salida (kg/día) | Remoción (%) |
|---|---:|---:|---:|---:|---:|
| DBO₅ | 180 | 35 | 18.000 | 3.500 | 80.56 |
| DQO | 420 | 120 | 42.000 | 12.000 | 71.43 |
| SST | 160 | 40 | 16.000 | 4.000 | 75.00 |
| Nitrógeno total | 35 | 15 | 3.500 | 1.500 | 57.14 |
| Fósforo total | 8 | 3 | 0.800 | 0.300 | 62.50 |

Fórmulas:

- `Carga (kg/día) = Concentración (mg/L) × Caudal (m³/día) / 1000`
- `Carga removida = Carga de entrada − Carga de salida`
- `Eficiencia (%) = (C_entrada − C_salida) / C_entrada × 100` (si `C_entrada > 0`).

Se supone **igual caudal de entrada y salida**. Si la entrada es cero, la eficiencia se muestra como no definida. Una eficiencia negativa representa aumento de concentración. No sumes indicadores distintos como si fueran masas de sustancias químicas independientes.

## 4. Seguridad y límites del prototipo

AquaCalc 3.0 es una base funcional para proyectos académicos, **no una plataforma de identidad lista para producción**. Para abrir registros al público o almacenar información real de terceros faltan, entre otros:

- Verificación de correo electrónico, recuperación segura de contraseña y gestión de sesiones persistentes.
- Protección antiautomatización/rate-limiting de nivel servidor, auditoría, monitoreo y políticas de retención.
- TLS/HTTPS en el alojamiento, permisos de base de datos mínimos, respaldos y gestión de incidentes.
- Revisión de privacidad, consentimiento y manejo de datos personales conforme a la normativa aplicable.

Para un despliegue público más serio, considera **autenticación administrada** (p. ej., Supabase Auth) con políticas de acceso por usuario en la base de datos. No ingreses datos personales o resultados confidenciales en una instalación de prueba.

## 5. Ejecutar pruebas

```bash
python -m pip install pytest
python -m pytest -q
```

## Archivos

```text
AquaCalc_3_0/
├── INICIAR_AQUACALC3.bat# Inicio rápido en Windows
├── app.py                # Interfaz, panel y navegación
├── calculos.py           # Motor de cálculos
├── auth.py               # Hash y validación de contraseñas
├── database.py           # Usuarios, proyectos e historial
├── requirements.txt      # Dependencias
├── .streamlit/config.toml# Tema y puerto
├── .env.example          # Ejemplo de configuración
├── .gitignore            # Excluye datos y secretos
└── tests/                # Pruebas automáticas
```

**Nota sobre compatibilidad:** AquaCalc 3.0 se reconstruyó usando las fórmulas y parámetros conocidos de AquaCalc 2.0. No se modificó el repositorio original porque no se recibió su código fuente. Si existen reglas adicionales en tu versión 2.0, habrá que revisarlas antes de sustituirla.
