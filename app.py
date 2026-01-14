import streamlit as st
from datetime import datetime
import os
import json
import base64
import sqlite3

def safe_rerun():
    try:
        if hasattr(st, "rerun"):
            st.rerun()
        elif hasattr(st, "experimental_rerun"):
            st.experimental_rerun()
    except Exception:
        pass

# Configuração da página e CSS
st.set_page_config(page_title="LZDatingApp", page_icon="💜", layout="wide")

DB_FILE = "db.json"
SQL_DB_FILE = "lzdating.db"


def serializar_usuarios(usuarios):
    lista_serializavel = []
    for u in usuarios:
        u_copy = u.copy()
        u_copy["likes_enviados"] = list(u["likes_enviados"])
        u_copy["likes_recebidos"] = list(u["likes_recebidos"])
        u_copy["matches"] = list(u["matches"])
        if u_copy["foto"]:
            u_copy["foto"] = base64.b64encode(u_copy["foto"]).decode("utf-8")
        lista_serializavel.append(u_copy)
    return lista_serializavel


def deserializar_usuarios(lista_json):
    lista_recuperada = []
    for u in lista_json:
        u["likes_enviados"] = set(u["likes_enviados"])
        u["likes_recebidos"] = set(u["likes_recebidos"])
        u["matches"] = set(u["matches"])
        if u["foto"]:
            try:
                u["foto"] = base64.b64decode(u["foto"])
            except:
                u["foto"] = None
        lista_recuperada.append(u)
    return lista_recuperada


def init_db_sqlite():
    conn = sqlite3.connect(SQL_DB_FILE)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            nome TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            senha TEXT NOT NULL,
            idade INTEGER,
            genero TEXT,
            procura TEXT,
            cidade TEXT,
            bio TEXT,
            interesses TEXT,
            foto BLOB,
            verificado INTEGER DEFAULT 0
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            remetente_id INTEGER NOT NULL,
            destinatario_id INTEGER NOT NULL,
            texto TEXT NOT NULL,
            quando TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS likes (
            from_id INTEGER NOT NULL,
            to_id INTEGER NOT NULL,
            PRIMARY KEY (from_id, to_id)
        )
        """
    )
    conn.commit()
    conn.close()


def salvar_db_sqlite():
    try:
        conn = sqlite3.connect(SQL_DB_FILE)
        cur = conn.cursor()
        cur.execute("DELETE FROM users")
        cur.execute("DELETE FROM messages")
        cur.execute("DELETE FROM likes")
        for u in st.session_state["usuarios"]:
            if isinstance(u["interesses"], list):
                interesses_txt = ",".join(u["interesses"])
            else:
                interesses_txt = str(u["interesses"])
            cur.execute(
                "INSERT INTO users (id, nome, email, senha, idade, genero, procura, cidade, bio, interesses, foto, verificado) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    u["id"],
                    u["nome"],
                    u["email"],
                    u["senha"],
                    u["idade"],
                    u["genero"],
                    u["procura"],
                    u["cidade"],
                    u["bio"],
                    interesses_txt,
                    u["foto"],
                    1 if u["verificado"] else 0,
                ),
            )
            for alvo_id in u["likes_enviados"]:
                cur.execute(
                    "INSERT OR IGNORE INTO likes (from_id, to_id) VALUES (?, ?)",
                    (u["id"], alvo_id),
                )
        for chave, lista in st.session_state["mensagens"].items():
            for msg in lista:
                cur.execute(
                    "INSERT INTO messages (remetente_id, destinatario_id, texto, quando) VALUES (?,?,?,?)",
                    (
                        msg["remetente_id"],
                        msg["destinatario_id"],
                        msg["texto"],
                        msg["quando"],
                    ),
                )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Erro ao salvar DB SQLite: {e}")


def salvar_db():
    dados = {
        "usuarios": serializar_usuarios(st.session_state["usuarios"]),
        "mensagens": st.session_state["mensagens"],
    }
    try:
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=4)
    except Exception as e:
        st.error(f"Erro ao salvar dados: {e}")
    try:
        salvar_db_sqlite()
    except Exception as e:
        print(f"Erro ao espelhar SQLite: {e}")


def carregar_db():
    if not os.path.exists(DB_FILE):
        return [], {}
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            dados = json.load(f)
        usuarios = deserializar_usuarios(dados.get("usuarios", []))
        mensagens = dados.get("mensagens", {})
        return usuarios, mensagens
    except Exception as e:
        print(f"Erro ao carregar DB: {e}")
        return [], {}


def init_state():
    if "carregado" not in st.session_state:
        init_db_sqlite()
        usuarios_db, mensagens_db = carregar_db()
        st.session_state["usuarios"] = usuarios_db
        st.session_state["mensagens"] = mensagens_db
        st.session_state["carregado"] = True
    
    if "usuarios" not in st.session_state:
        st.session_state["usuarios"] = []
    if "usuario_atual_id" not in st.session_state:
        st.session_state["usuario_atual_id"] = None
    if "explorar_indice" not in st.session_state:
        st.session_state["explorar_indice"] = 0
    if "mensagens" not in st.session_state:
        st.session_state["mensagens"] = {}
    if "chat_com_id" not in st.session_state:
        st.session_state["chat_com_id"] = None


def proximo_usuario_id():
    usuarios = st.session_state["usuarios"]
    if not usuarios:
        return 1
    return max(u["id"] for u in usuarios) + 1


def encontrar_usuario_por_email(email):
    for u in st.session_state["usuarios"]:
        if u["email"].lower() == email.lower():
            return u
    return None


def encontrar_usuario_por_id(uid):
    for u in st.session_state["usuarios"]:
        if u["id"] == uid:
            return u
    return None


def registrar_usuario(nome, email, senha, idade, genero, procura, cidade, bio, interesses, foto):
    if not nome or not email or not senha or foto is None:
        return None, "Preencha todos os campos obrigatórios."
    if "@" not in email or "." not in email:
        return None, "E-mail inválido."
    if len(senha) < 4:
        return None, "A senha deve ter pelo menos 4 caracteres."
    if encontrar_usuario_por_email(email) is not None:
        return None, "Já existe uma conta com este e-mail"
    novo = {
        "id": proximo_usuario_id(),
        "nome": nome.strip(),
        "email": email.strip(),
        "senha": senha,
        "idade": idade,
        "genero": genero,
        "procura": procura,
        "cidade": cidade.strip(),
        "bio": bio.strip(),
        "interesses": interesses,
        "foto": foto,
        "verificado": False,
        "likes_enviados": set(),
        "likes_recebidos": set(),
        "matches": set(),
    }
    st.session_state["usuarios"].append(novo)
    salvar_db()
    return novo, None


def autenticar(email, senha):
    usuario = encontrar_usuario_por_email(email)
    if usuario is None:
        return None, "Conta não encontrada"
    if usuario["senha"] != senha:
        return None, "Senha incorreta"
    return usuario, None


def candidatos_para(usuario):
    usuarios = st.session_state["usuarios"]
    candidatos = []
    for u in usuarios:
        if u["id"] == usuario["id"]:
            continue
        if u["id"] in usuario["matches"]:
            continue
        if u["id"] in usuario["likes_enviados"]:
            continue
        if usuario["procura"] != "Todos" and u["genero"] != usuario["procura"]:
            continue
        if u["procura"] != "Todos" and usuario["genero"] != u["procura"]:
            continue
        candidatos.append(u)
    return candidatos


def registrar_like(usuario, alvo):
    usuario["likes_enviados"].add(alvo["id"])
    alvo["likes_recebidos"].add(usuario["id"])
    match = False
    if usuario["id"] in alvo["likes_enviados"]:
        usuario["matches"].add(alvo["id"])
        alvo["matches"].add(usuario["id"])
        match = True
    salvar_db()
    return match


def chave_chat(id1, id2):
    if id1 is None or id2 is None:
        return None
    if id1 <= id2:
        return f"{id1}-{id2}"
    return f"{id2}-{id1}"


def registrar_mensagem(remetente_id, destinatario_id, texto):
    chave = chave_chat(remetente_id, destinatario_id)
    if chave is None:
        return
    if chave not in st.session_state["mensagens"]:
        st.session_state["mensagens"][chave] = []
    st.session_state["mensagens"][chave].append(
        {
            "remetente_id": remetente_id,
            "destinatario_id": destinatario_id,
            "texto": texto,
            "quando": datetime.now().strftime("%d/%m/%Y %H:%M"),
        }
    )
    salvar_db()


def mensagens_do_chat(id1, id2):
    chave = chave_chat(id1, id2)
    if chave is None:
        return []
    return st.session_state["mensagens"].get(chave, [])


def dados_completos_usuario(uid):
    usuarios = st.session_state.get("usuarios", [])
    usuario = None
    for u in usuarios:
        if u["id"] == uid:
            usuario = u
            break
    if usuario is None:
        return {}
    mapa_id_para_usuario = {u["id"]: u for u in usuarios}
    perfil = {
        "id": usuario["id"],
        "nome": usuario["nome"],
        "email": usuario["email"],
        "idade": usuario["idade"],
        "genero": usuario["genero"],
        "procura": usuario["procura"],
        "cidade": usuario["cidade"],
        "bio": usuario["bio"],
        "interesses": usuario["interesses"],
        "verificado": usuario["verificado"],
    }
    likes_enviados_ids = sorted(list(usuario["likes_enviados"]))
    likes_recebidos_ids = sorted(list(usuario["likes_recebidos"]))
    matches_ids = sorted(list(usuario["matches"]))
    likes_enviados = []
    for lid in likes_enviados_ids:
        outro = mapa_id_para_usuario.get(lid)
        if outro:
            likes_enviados.append(
                {
                    "id": outro["id"],
                    "nome": outro["nome"],
                    "cidade": outro["cidade"],
                    "verificado": outro["verificado"],
                }
            )
    likes_recebidos = []
    for lid in likes_recebidos_ids:
        outro = mapa_id_para_usuario.get(lid)
        if outro:
            likes_recebidos.append(
                {
                    "id": outro["id"],
                    "nome": outro["nome"],
                    "cidade": outro["cidade"],
                    "verificado": outro["verificado"],
                }
            )
    matches = []
    for mid in matches_ids:
        outro = mapa_id_para_usuario.get(mid)
        if outro:
            matches.append(
                {
                    "id": outro["id"],
                    "nome": outro["nome"],
                    "cidade": outro["cidade"],
                    "verificado": outro["verificado"],
                }
            )
    todas_mensagens = []
    mensagens = st.session_state.get("mensagens", {})
    for chave, lista in mensagens.items():
        for msg in lista:
            if msg["remetente_id"] == uid or msg["destinatario_id"] == uid:
                remetente = mapa_id_para_usuario.get(msg["remetente_id"])
                destinatario = mapa_id_para_usuario.get(msg["destinatario_id"])
                todas_mensagens.append(
                    {
                        "remetente_id": msg["remetente_id"],
                        "remetente_nome": remetente["nome"] if remetente else None,
                        "destinatario_id": msg["destinatario_id"],
                        "destinatario_nome": destinatario["nome"] if destinatario else None,
                        "texto": msg["texto"],
                        "quando": msg["quando"],
                    }
                )
    return {
        "perfil": perfil,
        "likes_enviados_ids": likes_enviados_ids,
        "likes_recebidos_ids": likes_recebidos_ids,
        "matches_ids": matches_ids,
        "likes_enviados": likes_enviados,
        "likes_recebidos": likes_recebidos,
        "matches": matches,
        "mensagens": todas_mensagens,
    }


def deletar_usuario_atual():
    uid = st.session_state.get("usuario_atual_id")
    if uid is None:
        return
    usuarios = st.session_state.get("usuarios", [])
    usuarios_restantes = []
    for u in usuarios:
        if u["id"] == uid:
            continue
        if uid in u["likes_enviados"]:
            u["likes_enviados"].discard(uid)
        if uid in u["likes_recebidos"]:
            u["likes_recebidos"].discard(uid)
        if uid in u["matches"]:
            u["matches"].discard(uid)
        usuarios_restantes.append(u)
    st.session_state["usuarios"] = usuarios_restantes
    mensagens = st.session_state.get("mensagens", {})
    chaves_para_remover = []
    for chave, lista in mensagens.items():
        nova_lista = []
        for msg in lista:
            if msg["remetente_id"] == uid or msg["destinatario_id"] == uid:
                continue
            nova_lista.append(msg)
        if nova_lista:
            mensagens[chave] = nova_lista
        else:
            chaves_para_remover.append(chave)
    for chave in chaves_para_remover:
        del mensagens[chave]
    st.session_state["mensagens"] = mensagens
    st.session_state["usuario_atual_id"] = None
    st.session_state["chat_com_id"] = None
    salvar_db()


def badge_verificado():
    return "<span style='background:linear-gradient(135deg,#6a11cb,#2575fc);color:white;border-radius:999px;padding:2px 10px;font-size:0.75rem;margin-left:8px;'>Verificado</span>"


def layout_global():
    st.markdown(
        """
        <style>
        .main {
            background: radial-gradient(circle at top left, #1b1b3a, #050510);
            color: #ffffff;
        }
        section[data-testid="stSidebar"] {
            background: rgba(5,5,20,0.98);
            border-right: 1px solid rgba(255,255,255,0.05);
        }
        .stButton>button {
            border-radius: 999px;
            padding: 0.5rem 1.5rem;
            border: 0;
            background: linear-gradient(135deg,#ff4b8b,#ff8c37);
            color: white;
            font-weight: 600;
        }
        .stButton>button:hover {
            filter: brightness(1.08);
        }
        .cartao-perfil {
            background: rgba(15, 15, 40, 0.9);
            border-radius: 18px;
            padding: 1.2rem 1.4rem;
            border: 1px solid rgba(255,255,255,0.06);
            box-shadow: 0 18px 45px rgba(0,0,0,0.55);
        }
        .bubble-voce {
            background: linear-gradient(135deg,#ff4b8b,#ff8c37);
            color: white;
            padding: 0.5rem 0.9rem;
            border-radius: 16px 16px 0 16px;
            max-width: 78%;
            margin-left: auto;
            margin-bottom: 0.35rem;
        }
        .bubble-outro {
            background: rgba(15,15,40,0.95);
            color: white;
            padding: 0.5rem 0.9rem;
            border-radius: 16px 16px 16px 0;
            max-width: 78%;
            margin-right: auto;
            margin-bottom: 0.35rem;
            border: 1px solid rgba(255,255,255,0.05);
        }
        .timestamp {
            font-size: 0.7rem;
            opacity: 0.6;
            margin-top: 2px;
        }
        .footer-lz {
            margin-top: 3rem;
            padding-top: 1rem;
            border-top: 1px solid rgba(255,255,255,0.08);
            text-align: center;
            font-size: 0.85rem;
            opacity: 0.75;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def secao_autenticacao():
    st.subheader("Entre ou crie sua conta")
    tabs = st.tabs(["Entrar", "Criar conta"])

    with tabs[0]:
        with st.form("form_login"):
            email_login = st.text_input("E-mail")
            senha_login = st.text_input("Senha", type="password")
            enviado = st.form_submit_button("Entrar")
            if enviado:
                usuario, erro = autenticar(email_login, senha_login)
                if erro:
                    st.error(erro)
                else:
                    st.session_state["usuario_atual_id"] = usuario["id"]
                    st.success("Login realizado com sucesso")

    with tabs[1]:
        with st.form("form_cadastro"):
            col1, col2 = st.columns(2)
            with col1:
                nome = st.text_input("Nome")
                email = st.text_input("E-mail")
                senha = st.text_input("Senha", type="password")
                idade = st.number_input("Idade", min_value=18, max_value=100, value=23)
                cidade = st.text_input("Cidade")
            with col2:
                genero = st.selectbox("Seu gênero", ["Homem", "Mulher", "Outro"])
                procura = st.selectbox("Você está procurando", ["Homem", "Mulher", "Todos"])
                interesses_txt = st.text_input("Interesses (separe por vírgula)")
                bio = st.text_area("Bio", help="Fale um pouco sobre você")
                foto = st.file_uploader("Foto de perfil", type=["png", "jpg", "jpeg"])
            enviar_cadastro = st.form_submit_button("Criar conta")
            if enviar_cadastro:
                if not nome or not email or not senha or foto is None:
                    st.error("Preencha nome, e-mail, senha e envie uma foto de perfil")
                else:
                    interesses = [i.strip() for i in interesses_txt.split(",") if i.strip()]
                    novo, erro = registrar_usuario(
                        nome,
                        email,
                        senha,
                        int(idade),
                        genero,
                        procura,
                        cidade,
                        bio,
                        interesses,
                        foto.read() if foto is not None else None,
                    )
                    if erro:
                        st.error(erro)
                    else:
                        st.session_state["usuario_atual_id"] = novo["id"]
                        st.success("Conta criada com sucesso, você já está conectado")


def secao_explorar():
    usuario_atual = encontrar_usuario_por_id(st.session_state["usuario_atual_id"])
    st.subheader("Encontre sua conexão")
    candidatos = candidatos_para(usuario_atual)
    if not candidatos:
        st.info("Nenhuma sugestão disponível agora. Tente mais tarde ou ajuste suas preferências.")
        return
    if st.session_state["explorar_indice"] >= len(candidatos):
        st.session_state["explorar_indice"] = 0
    candidato = candidatos[st.session_state["explorar_indice"]]
    col_esq, col_dir = st.columns([2, 3])
    with col_esq:
        st.markdown("<div class='cartao-perfil'>", unsafe_allow_html=True)
        topo = f"<h3 style='margin-bottom:0.2rem;'>{candidato['nome']}, {candidato['idade']}"
        if candidato["verificado"]:
            topo += badge_verificado()
        topo += "</h3>"
        st.markdown(topo, unsafe_allow_html=True)
        if candidato["cidade"]:
            st.markdown(f"<p style='opacity:0.8;margin-bottom:0.4rem;'>{candidato['cidade']}</p>", unsafe_allow_html=True)
        if candidato["bio"]:
            st.markdown(f"<p style='margin-bottom:0.5rem;'>{candidato['bio']}</p>", unsafe_allow_html=True)
        if candidato["interesses"]:
            chips = " ".join(
                [f"<span style='background:rgba(255,255,255,0.05);padding:2px 8px;border-radius:999px;margin-right:4px;font-size:0.75rem;'>{i}</span>" for i in candidato["interesses"]]
            )
            st.markdown(chips, unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with col_dir:
        if candidato["foto"] is not None:
            st.image(candidato["foto"], use_column_width=True)
        else:
            st.markdown(
                "<div style='height:260px;border-radius:18px;border:1px dashed rgba(255,255,255,0.18);display:flex;align-items:center;justify-content:center;opacity:0.6;'>Sem foto enviada</div>",
                unsafe_allow_html=True,
            )
        col_like, col_passar = st.columns(2)
        with col_like:
            if st.button("Dar match ❤️", key=f"like_{candidato['id']}"):
                houve_match = registrar_like(usuario_atual, candidato)
                st.session_state["explorar_indice"] += 1
                if houve_match:
                    st.success(f"Deu match com {candidato['nome']}!")
                else:
                    st.success(f"Você demonstrou interesse em {candidato['nome']}")
                safe_rerun()
        with col_passar:
            if st.button("Passar", key=f"pass_{candidato['id']}"):
                st.session_state["explorar_indice"] += 1
                safe_rerun()


def secao_conversas():
    usuario_atual = encontrar_usuario_por_id(st.session_state["usuario_atual_id"])
    st.subheader("Suas conversas")
    if not usuario_atual["matches"]:
        st.info("Você ainda não tem matches. Comece explorando perfis.")
        return
    col_lista, col_chat = st.columns([1, 2])
    with col_lista:
        st.markdown("### Matches")
        opcoes = []
        mapa_id_para_label = {}
        for mid in usuario_atual["matches"]:
            outro = encontrar_usuario_por_id(mid)
            if outro is None:
                continue
            label = outro["nome"]
            if outro["verificado"]:
                label += " ✓"
            
            # Garantir label única para o caso de nomes duplicados
            base_label = label
            count = 1
            while label in mapa_id_para_label:
                count += 1
                label = f"{base_label} ({count})"
            
            opcoes.append(label)
            mapa_id_para_label[label] = outro["id"]
        if not opcoes:
            st.info("Nenhum match disponível.")
            return
        escolhido_label = st.radio("Escolha com quem conversar", opcoes)
        escolhido_id = mapa_id_para_label[escolhido_label]
        st.session_state["chat_com_id"] = escolhido_id
    with col_chat:
        outro = encontrar_usuario_por_id(st.session_state["chat_com_id"])
        if outro is None:
            st.info("Selecione um match para visualizar a conversa.")
            return
        titulo = f"{outro['nome']}"
        if outro["verificado"]:
            titulo += " ✓"
        st.markdown(f"### Conversa com {titulo}")
        historico = mensagens_do_chat(usuario_atual["id"], outro["id"])
        chat_box = st.container()
        with chat_box:
            if not historico:
                st.write("Nenhuma mensagem ainda. Que tal enviar a primeira?")
            else:
                for msg in historico:
                    if msg["remetente_id"] == usuario_atual["id"]:
                        st.markdown(
                            f"<div class='bubble-voce'>{msg['texto']}<div class='timestamp'>{msg['quando']}</div></div>",
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            f"<div class='bubble-outro'><strong>{outro['nome']}</strong><br>{msg['texto']}<div class='timestamp'>{msg['quando']}</div></div>",
                            unsafe_allow_html=True,
                        )
        with st.form("form_chat"):
            nova_msg = st.text_input("Sua mensagem", "")
            enviar = st.form_submit_button("Enviar")
            if enviar and nova_msg.strip():
                registrar_mensagem(usuario_atual["id"], outro["id"], nova_msg.strip())
                safe_rerun()


def secao_verificacao():
    usuario_atual = encontrar_usuario_por_id(st.session_state["usuario_atual_id"])
    st.subheader("Verificação de identidade")
    if usuario_atual["verificado"]:
        st.success("Seu perfil já está verificado.")
        return
    st.write(
        "Para aumentar a segurança e a confiança, faça uma verificação rápida. "
        "As informações abaixo são usadas apenas para confirmar que é realmente você."
    )
    with st.form("form_verificacao"):
        col1, col2 = st.columns(2)
        with col1:
            selfie = st.file_uploader("Envie uma selfie atual", type=["png", "jpg", "jpeg"])
        with col2:
            doc = st.file_uploader("Foto de um documento com foto", type=["png", "jpg", "jpeg"])
        frase = st.text_input("Digite a frase de segurança", help="Exemplo: 'Eu sou realmente eu e aceito os termos.'")
        confirmar = st.form_submit_button("Enviar para análise")
        if confirmar:
            if not selfie or not doc or not frase.strip():
                st.error("Envie selfie, documento e preencha a frase de segurança.")
            else:
                usuario_atual["verificado"] = True
                salvar_db()
                st.success("Dados enviados e verificados. Seu perfil agora aparece com selo de verificação.")
                safe_rerun()


def footer_lz():
    if os.path.exists("assets/logo_lzworldstech.png"):
        col_lz1, col_lz2, col_lz3 = st.columns([1, 1, 1])
        with col_lz2:
            st.image("assets/logo_lzworldstech.png", width=100)
    elif os.path.exists("logo_lzworldstech.png"):
         col_lz1, col_lz2, col_lz3 = st.columns([1, 1, 1])
         with col_lz2:
            st.image("logo_lzworldstech.png", width=100)

    st.markdown(
        """
        <div class="footer-lz">
            LZDatingApp • Criado por <strong>lzworldstech</strong>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main():
    init_state()
    layout_global()

    # --- LOGO DO INÍCIO ---
    if os.path.exists("assets/logo_inicio.png"):
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.image("assets/logo_inicio.png", width=200)
    elif os.path.exists("logo_inicio.png"):
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.image("logo_inicio.png", width=200)

    col_logo, col_titulo = st.columns([1, 3])
    with col_logo:
        st.markdown(
            "<div style='width:64px;height:64px;border-radius:24px;background:linear-gradient(135deg,#ff4b8b,#ff8c37);display:flex;align-items:center;justify-content:center;font-size:1.8rem;'>💜</div>",
            unsafe_allow_html=True,
        )
    with col_titulo:
        st.markdown(
            "<h1 style='margin-bottom:0.2rem;'>LZDatingApp</h1>"
            "<p style='opacity:0.8;margin-bottom:0;'>Encontros modernos, conversas autênticas e perfis verificados.</p>",
            unsafe_allow_html=True,
        )
    st.sidebar.title("LZDatingApp")
    if st.session_state["usuario_atual_id"] is not None:
        usuario = encontrar_usuario_por_id(st.session_state["usuario_atual_id"])
        if usuario is not None:
            nome_label = usuario["nome"]
            if usuario["verificado"]:
                nome_label += " ✓"
            st.sidebar.markdown(f"Conectado como **{nome_label}**")
            if st.sidebar.button("Sair"):
                st.session_state["usuario_atual_id"] = None
                st.session_state["chat_com_id"] = None
                safe_rerun()
            with st.sidebar.expander("Configurações da conta"):
                dados = dados_completos_usuario(usuario["id"])
                if dados:
                    dados_json = json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8")
                    st.download_button(
                        "Baixar meus dados (JSON)",
                        data=dados_json,
                        file_name=f"lzdatingapp_dados_usuario_{usuario['id']}.json",
                        mime="application/json",
                    )
                st.markdown("Excluir perfil permanentemente")
                confirmar_exclusao = st.checkbox("Estou ciente que essa ação é irreversível")
                if st.button("Excluir meu perfil"):
                    if confirmar_exclusao:
                        deletar_usuario_atual()
                        st.success("Seu perfil foi excluído com sucesso.")
                        safe_rerun()
                    else:
                        st.warning("Marque a confirmação antes de excluir seu perfil.")
    pagina = st.sidebar.radio("Navegação", ["Início", "Explorar", "Conversas", "Verificação"])
    if st.session_state["usuario_atual_id"] is None:
        secao_autenticacao()
        if pagina != "Início":
            st.info("Entre ou crie sua conta para acessar todas as funcionalidades.")
    else:
        if pagina == "Início":
            st.markdown("### Bem-vindo de volta")
            st.write("Use o menu lateral para explorar perfis, ver seus matches e conversar.")
        elif pagina == "Explorar":
            secao_explorar()
        elif pagina == "Conversas":
            secao_conversas()
        elif pagina == "Verificação":
            secao_verificacao()
    footer_lz()


if __name__ == "__main__":
    main()

