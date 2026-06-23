import streamlit as st
import google.generativeai as genai
import json

# ==========================================
# CONFIGURACIÓN DE PÁGINA Y ESTILOS
# ==========================================
st.set_page_config(
    page_title="Simulador de Junta Directiva Virtual - FNE Icesi",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Estilos CSS personalizados para una interfaz ejecutiva limpia
st.markdown("""
    <style>
    .main {
        background-color: #f8f9fa;
    }
    .stButton>button {
        background-color: #1e3a8a;
        color: white;
        border-radius: 6px;
        border: none;
        padding: 0.5rem 1rem;
        font-weight: bold;
    }
    .stButton>button:hover {
        background-color: #172554;
        color: #f8f9fa;
    }
    .board-header {
        background-color: #1e3a8a;
        color: white;
        padding: 1.5rem;
        border-radius: 8px;
        margin-bottom: 2rem;
        text-align: center;
    }
    .chat-bubble-user {
        background-color: #e2e8f0;
        padding: 1rem;
        border-radius: 12px 12px 0px 12px;
        margin-bottom: 1rem;
        color: #1e293b;
    }
    .chat-bubble-board {
        background-color: #f1f5f9;
        border-left: 5px solid #1e3a8a;
        padding: 1rem;
        border-radius: 0px 12px 12px 12px;
        margin-bottom: 1rem;
        color: #0f172a;
    }
    .status-card {
        background-color: #ffffff;
        border: 1px solid #e2e8f0;
        padding: 1rem;
        border-radius: 8px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1);
    }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# GESTIÓN DE CREDENCIALES DE API
# ==========================================
api_key = ""
if "GEMINI_API_KEY" in st.secrets:
    api_key = st.secrets["GEMINI_API_KEY"]
else:
    # Sidebar fallback si no está configurada la clave en Streamlit Secrets
    st.sidebar.warning("⚠️ No se detectó la clave GEMINI_API_KEY en Streamlit Secrets.")
    api_key = st.sidebar.text_input("Ingresa tu Gemini API Key manualmente:", type="password")

# Inicializar cliente de Google AI si la clave está disponible
if api_key:
    genai.configure(api_key=api_key)
else:
    st.info("👋 Por favor, configura tu API Key en el panel lateral de Streamlit o mediante Secrets para comenzar.")

# ==========================================
# INICIALIZACIÓN DEL ESTADO DE SESIÓN (SESSION STATE)
# ==========================================
if "step" not in st.session_state:
    st.session_state.step = "setup"  # setup | simulation | deliberation
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "round_count" not in st.session_state:
    st.session_state.round_count = 0  # Max 3 rondas antes de la deliberación
if "proposal" not in st.session_state:
    st.session_state.proposal = ""
if "nivel" not in st.session_state:
    st.session_state.nivel = "Intermedio"
if "empresa" not in st.session_state:
    st.session_state.empresa = "NEXORA S.A.S."

# ==========================================
# PASO 1: PANTALLA DE CONFIGURACIÓN (SETUP)
# ==========================================
if st.session_state.step == "setup":
    st.markdown('<div class="board-header"><h1>🏢 Simulador de Junta Directiva Virtual</h1><p>Facultad de Negocios y Economía — Universidad Icesi</p></div>', unsafe_allow_html=True)
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("⚙️ Parámetros del Simulador")
        st.session_state.nivel = st.selectbox(
            "Nivel de Exigencia Académica",
            ["Básico (Primeros Semestres)", "Intermedio (Análisis Riguroso)", "Avanzado (Exigencia Ejecutiva)"]
        )
        
        st.session_state.empresa = st.text_input("Empresa de Estudio", value="NEXORA S.A.S.")
        sector = st.selectbox("Sector de la Empresa", ["Salud Digital (HealthTech)", "Bienes de Consumo", "Sostenibilidad y Agro", "Finanzas y Fintech"])
        
        st.info("""
        **Reglas del juego de rol:**
        1. Presentarás tu informe/propuesta.
        2. La junta iniciará con tres preguntas de encuadre obligatorias.
        3. Se desarrollará un debate interactivo de exactamente **3 rondas** de preguntas y respuestas.
        4. Al finalizar, la junta deliberará y emitirá un veredicto definitivo.
        """)
        
    with col2:
        st.subheader("📝 Presenta tu Propuesta")
        proposal_input = st.text_area(
            "Pega aquí el informe o resumen de propuesta de tu equipo:",
            height=300,
            placeholder="Ejemplo:\n1. Problema: Demora en citas médicas...\n2. Solución: App de telemedicina...\n3. Monetización: Suscripción mensual..."
        )
        
        if st.button("Iniciar Presentación ante la Junta"):
            if not api_key:
                st.error("❌ No puedes iniciar sin configurar una Gemini API Key válida.")
            elif not proposal_input.strip():
                st.error("❌ Por favor, escribe o pega una propuesta antes de continuar.")
            else:
                st.session_state.proposal = proposal_input
                st.session_state.step = "simulation"
                st.session_state.chat_history = []
                st.session_state.round_count = 0
                
                # Generar el prompt de sistema basado en las selecciones
                system_prompt = f"""
                Eres una Junta Directiva Virtual de la empresa {st.session_state.empresa} (Sector: {sector}).
                El nivel académico de los estudiantes es: {st.session_state.nivel}.
                Tu junta directiva está compuesta por tres perfiles clave con lógicas de cuestionamiento diferentes:
                1. ANDRÉS SALAZAR (CEO): Visión estratégica, escalabilidad y largo plazo.
                2. CLAUDIA RESTREPO (CFO): Números, ROI, punto de equilibrio y presupuesto.
                3. SOFÍA MÉNDEZ (CMO): Segmentación, canales y propuesta de valor hacia el cliente.

                Misión: Evaluar rigurosamente la propuesta que te presentará el estudiante. No eres tutor, eres un evaluador exigente.
                
                Reglas obligatorias de flujo:
                - En tu PRIMER mensaje (al recibir la propuesta), saluda de forma corporativa y presenta de inmediato las siguientes TRES preguntas de encuadre en una lista estructurada:
                  a) Presenten la propuesta en 60 segundos: problema, solución y a quién va dirigida.
                  b) ¿Cuál es el supuesto más crítico de su modelo y qué pasa si falla?
                  c) ¿Han validado esta idea con alguien fuera de su equipo?
                  
                - Durante los siguientes turnos, los directivos intervienen de forma alternada, haciendo un máximo de 2 preguntas precisas.
                - Comienza cada intervención de los directivos con su nombre en mayúsculas (ej: ANDRÉS SALAZAR (CEO):)
                - NO des la deliberación ni la nota final hasta que el sistema explícitamente te lo solicite o se cumplan las rondas del debate.
                """
                
                st.session_state.system_prompt = system_prompt
                
                # Llamar al modelo para la apertura
                try:
                    model = genai.GenerativeModel(
                        model_name="gemini-1.5-flash",
                        system_instruction=system_prompt
                    )
                    
                    # Generamos el mensaje inicial mandando la propuesta
                    response = model.generate_content(
                        f"A continuación, presento nuestra propuesta formal de negocio para su evaluación:\n\n{proposal_input}"
                    )
                    
                    # Guardamos en el historial del chat
                    st.session_state.chat_history.append({"role": "assistant", "content": response.text})
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al conectar con la API de Gemini: {str(e)}")

# ==========================================
# PASO 2: SIMULACIÓN INTERACTIVA (SIMULATION)
# ==========================================
elif st.session_state.step == "simulation":
    st.markdown('<div class="board-header"><h1>🏢 Sesión de Junta Directiva en Progreso</h1><p>Responde a los cuestionamientos de los directivos</p></div>', unsafe_allow_html=True)
    
    # Layout de dos columnas para visualización de estado y el chat
    col_sidebar, col_chat = st.columns([1, 3])
    
    with col_sidebar:
        st.markdown("### 📊 Estado de la Sesión")
        st.markdown(f"**Empresa:** {st.session_state.empresa}")
        st.markdown(f"**Nivel de Exigencia:** {st.session_state.nivel}")
        
        # Barra de progreso del debate
        progreso = min(st.session_state.round_count / 3, 1.0)
        st.progress(progreso)
        st.markdown(f"**Rondas completadas:** {st.session_state.round_count} de 3")
        
        with st.expander("🔍 Ver propuesta entregada"):
            st.write(st.session_state.proposal)
            
        if st.button("❌ Terminar y Deliberar ya"):
            st.session_state.step = "deliberation"
            st.rerun()

    with col_chat:
        # Mostrar el historial de chat acumulado
        for msg in st.session_state.chat_history:
            if msg["role"] == "assistant":
                st.markdown(f'<div class="chat-bubble-board"><b>💼 Junta Directiva:</b><br>{msg["content"]}</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="chat-bubble-user"><b>🎓 Estudiantes (Tú):</b><br>{msg["content"]}</div>', unsafe_allow_html=True)
        
        # Si no hemos alcanzado el límite de 3 rondas, mostramos el cuadro de texto para responder
        if st.session_state.round_count < 3:
            with st.form(key="chat_form", clear_on_submit=True):
                user_response = st.text_area("Escribe tu respuesta a la junta directiva:", height=120, placeholder="Argumenta tu respuesta con datos, lógica empresarial y claridad...")
                submit_button = st.form_submit_with_click(label="Enviar Respuesta a la Junta")
                
                if submit_button and user_response.strip():
                    # Agregar respuesta del usuario a historial
                    st.session_state.chat_history.append({"role": "user", "content": user_response})
                    st.session_state.round_count += 1
                    
                    # Llamada a la API de Gemini para la respuesta de la junta
                    try:
                        # Re-construir historial para pasar al modelo y mantener memoria
                        messages_api = []
                        for m in st.session_state.chat_history:
                            role_name = "model" if m["role"] == "assistant" else "user"
                            messages_api.append({"role": role_name, "parts": [m["content"]]})
                        
                        model = genai.GenerativeModel(
                            model_name="gemini-1.5-flash",
                            system_instruction=st.session_state.system_prompt
                        )
                        
                        # Si es la última ronda, pedirle directamente que transicione a la Deliberación
                        if st.session_state.round_count >= 3:
                            prompt_final = "Esta es nuestra última respuesta. Por favor, realiza la DELIBERACIÓN FINAL siguiendo la estructura estricta: FORTALEZAS IDENTIFICADAS, PUNTOS CIEGOS DETECTADOS, TRES RECOMENDACIONES ESPECÍFICAS, DECISIÓN PROVISIONAL (Aprobada, Condicionada o No Procede)."
                            messages_api.append({"role": "user", "parts": [prompt_final]})
                        
                        response = model.generate_content(messages_api)
                        
                        st.session_state.chat_history.append({"role": "assistant", "content": response.text})
                        
                        # Si llegamos a la ronda límite, cambiamos el paso automáticamente
                        if st.session_state.round_count >= 3:
                            st.session_state.step = "deliberation"
                        
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al enviar respuesta: {str(e)}")
        else:
            st.success("🎉 Rondas completadas. Procesando deliberación de la Junta...")
            if st.button("Ver Dictamen Final"):
                st.session_state.step = "deliberation"
                st.rerun()

# ==========================================
# PASO 3: DELIBERACIÓN FINAL (DELIBERATION)
# ==========================================
elif st.session_state.step == "deliberation":
    st.markdown('<div class="board-header" style="background-color: #064e3b;"><h1>📊 Dictamen y Deliberación Final</h1><p>Resultados oficiales de la sustentación corporativa</p></div>', unsafe_allow_html=True)
    
    # Si por alguna razón el chat finalizó sin el mensaje de deliberación, lo forzamos
    last_msg = st.session_state.chat_history[-1] if st.session_state.chat_history else {}
    deliberation_text = ""
    
    if last_msg and last_msg["role"] == "assistant" and "DELIBERACIÓN" in last_msg["content"].upper():
        deliberation_text = last_msg["content"]
    else:
        # Solicitar deliberación final explícita por si acaso
        with st.spinner("La junta está analizando su desempeño..."):
            try:
                messages_api = []
                for m in st.session_state.chat_history:
                    role_name = "model" if m["role"] == "assistant" else "user"
                    messages_api.append({"role": role_name, "parts": [m["content"]]})
                
                messages_api.append({
                    "role": "user", 
                    "parts": ["Por favor, genera ahora la DELIBERACIÓN FINAL estructurada obligatoria: FORTALEZAS IDENTIFICADAS, PUNTOS CIEGOS DETECTADOS, TRES RECOMENDACIONES ESPECÍFICAS y DECISIÓN PROVISIONAL [A, B o C]."]
                })
                
                model = genai.GenerativeModel(
                    model_name="gemini-1.5-flash",
                    system_instruction=st.session_state.system_prompt
                )
                response = model.generate_content(messages_api)
                deliberation_text = response.text
                st.session_state.chat_history.append({"role": "assistant", "content": deliberation_text})
            except Exception as e:
                st.error(f"Error al generar deliberación: {str(e)}")
    
    # Mostrar la Deliberación de forma destacada
    st.markdown("### 📋 Evaluación Oficial de la Junta Directiva")
    st.markdown(f'<div class="chat-bubble-board" style="border-left-color: #059669; font-size: 1.1rem; line-height: 1.6;">{deliberation_text}</div>', unsafe_allow_html=True)
    
    # Botón para descargar el reporte de la clase
    st.markdown("---")
    st.subheader("📥 Reporte de Sustentación para el Profesor")
    st.write("Descarga este reporte y súbelo a la plataforma de aprendizaje institucional de tu universidad como evidencia de tu sustentación.")
    
    # Estructurar todo el historial en un texto plano limpio para la descarga
    report_data = f"REPORTE DE SUSTENTACIÓN - JUNTA DIRECTIVA VIRTUAL\n"
    report_data += f"Empresa Evaluada: {st.session_state.empresa}\n"
    report_data += f"Nivel de Exigencia: {st.session_state.nivel}\n"
    report_data += f"==================================================\n\n"
    report_data += f"PROPUESTA PRESENTADA:\n{st.session_state.proposal}\n\n"
    report_data += f"==================================================\n"
    report_data += f"HISTORIAL DE DEBATE Y DELIBERACIÓN:\n\n"
    
    for i, msg in enumerate(st.session_state.chat_history):
        autor = "JUNTA DIRECTIVA" if msg["role"] == "assistant" else "ESTUDIANTES"
        report_data += f"[{autor}]:\n{msg['content']}\n"
        report_data += f"--------------------------------------------------\n"
        
    st.download_button(
        label="Descargar Reporte en TXT",
        data=report_data,
        file_name=f"Reporte_Junta_{st.session_state.empresa.replace(' ', '_')}.txt",
        mime="text/plain"
    )
    
    # Botón para reiniciar el simulador
    if st.button("🔄 Reiniciar Simulador (Nueva Propuesta)"):
        st.session_state.step = "setup"
        st.session_state.chat_history = []
        st.session_state.round_count = 0
        st.session_state.proposal = ""
        st.rerun()
