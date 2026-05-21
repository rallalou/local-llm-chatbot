from flask import Flask, request, jsonify, render_template
import lmstudio as lms
import atexit
import time
import os
from werkzeug.utils import secure_filename
from doc_readers.extractors import extract_doc_text



app = Flask(__name__)
# pas besoin car tout est local interne on ne passe plus par http 3000 CORS(app)   autorise le front local (localhost) à appeler l'API

MODEL_ID = "ibm/granite-4-h-tiny"
LMSTUDIO_HOST = "127.0.0.1:1234"

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

MAX_DOC_CHARS = 12001   # limite texte par doc envoyé au modèle
MAX_PDF_PAGES = 10      # limite pages lues (évite gros pdf)


# Au démarrage: on ne charge PAS le modèle tout de suite
client = None
model = None
last_error = None


def get_model():
    """
    Lazy init:
    - crée le client si besoin
    - récupère/charge le modèle si besoin
    - garde en mémoire (cache) pour les prochains appels
    """
    global client, model, last_error

    if model is not None:
        return model

    try:
        if client is None:
            client = lms.Client(api_host=LMSTUDIO_HOST)  # host:port (pas http://)

        # Récupère le handle du modèle (LM Studio peut le charger si nécessaire)
        model = client.llm.model(MODEL_ID)

        last_error = None
        return model

    except Exception as e:
        last_error = str(e)
        model = None
        return None



@app.get("/")
def home():
    # 1) Flask lit templates/index.html
    # 2) Il renvoie du HTML au navigateur
    return render_template("index.html")





# ✅ GET simple: est-ce que Flask tourne ? route superficielle
@app.get("/health")
def health():
    return jsonify({"ok": True, "time": time.time()})


# ✅ GET pédagogique: statut LM Studio / modèle
# - /model          -> juste statut (ne force pas le chargement si pas prêt)
# - /model?load=1   -> tente de charger (lazy init déclenché)
@app.get("/model")
def model_status():
    load = request.args.get("load") == "1"

    if load:
        m = get_model()
        if m is None:
            return jsonify({"ok": False, "loaded": False, "model_id": MODEL_ID, "error": last_error}), 503
        return jsonify({"ok": True, "loaded": True, "model_id": MODEL_ID})

    # sans load=1, on ne force rien: on dit juste si on a déjà un modèle en mémoire
    return jsonify({
        "ok": True,
        "loaded": model is not None,
        "model_id": MODEL_ID,
        "last_error": last_error
    })




@atexit.register
def cleanup():
    # Ferme proprement le client quand tu arrêtes le serveur (Ctrl+C)
    global client
    try:
        if client is not None and hasattr(client, "close"):
            client.close()
    except Exception:
        pass

def llm_to_text(result) -> str:
    """
    Selon la version de lmstudio, model.respond(...) peut renvoyer:
    - une string
    - un objet avec .content / .text / etc.
    On sécurise la conversion en texte.
    """
    if isinstance(result, str):
        return result

    for attr in ("content", "text", "message", "output"):
        if hasattr(result, attr):
            val = getattr(result, attr)
            # au cas où ce serait une méthode
            if callable(val):
                try:
                    val = val()
                except Exception:
                    continue
            if isinstance(val, str):
                return val

    return str(result)

@app.route("/chat", methods=["POST"])
def chat():
    user_message = ""

    # 1) Si JSON. --- récupérer message + fichiers ---
    if request.is_json:
        data = request.get_json(force=True)
        user_message = (data.get("message", "") or "").strip()
        files = []

    else:
        # 2) Si multipart/form-data (nouveau mode fichiers)
        user_message = (request.form.get("message") or "").strip()
        files = request.files.getlist("files")

    if not user_message and not files:
        return jsonify({"reply": "⚠️ Message vide et aucun fichier."}), 400
    
# --- récupérer modèle ---
    m = get_model()
    if m is None:
        return jsonify({"reply": f"❌ Modèle indisponible: {last_error}"}), 503


# (Optionnel) traiter les fichiers: ici on les sauvegarde juste
    
    docs_blocks = []   # contiendra le texte extrait des documents
    saved = []         # juste pour log / affichage

    
    for f in files:
        if not f or not f.filename:
            continue

        #assert f.filename is not None
        filename = secure_filename(f.filename)
        path = os.path.join(UPLOAD_DIR, filename)
        f.save(path)
        saved.append(filename)

    # ✅ ICI on utilise extractors.py : lecture du fichier
        extraction = extract_doc_text(path, max_chars=MAX_DOC_CHARS, max_pages=MAX_PDF_PAGES)
        text = (extraction.text or "").strip()
    
        if not text:
            # PDF scan/protégé possible → on informe
            warn = " | ".join(extraction.warnings or [])
            if extraction.warnings:
                warn = " | ".join(extraction.warnings)
                docs_blocks.append(f"[Document: {filename}]\n(⚠️ Texte vide. {warn})")
        else:
            docs_blocks.append(f"[Document: {filename}]\n{text}")

    # --- construire prompt final ---
    try:
        final_prompt = user_message

        if docs_blocks:
            context = "\n\n".join(docs_blocks)
            final_prompt = (
            "Tu es un assistant. Utilise le contenu des documents ci-dessous pour répondre.\n"
            "Si l'information n'est pas dans les documents, dis-le clairement.\n\n"
            f"{context}\n\n"
            f"Question utilisateur: {user_message}"
            )
        assert model is not None  # ici tu garantis que m n'est pas None
        result = model.respond(final_prompt)


        reply_text = llm_to_text(result)
        return jsonify({"reply": reply_text})
    
    except Exception as e:
        return jsonify({"reply": f"❌ Erreur backend : {e}"}), 500

if __name__ == "__main__":
    # Le backend tourne en local sur 127.0.0.1:5000
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
