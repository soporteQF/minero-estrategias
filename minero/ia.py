"""Capa de IA opcional (Fase 6). Apagada por defecto: con proveedor "ninguno" no se hace ninguna llamada.

Solo redacta comentarios sobre el resumen diario. Nunca aprueba ni retira estrategias: eso lo decide el validador.
Proveedores: ollama (modelo local en tu PC), openai (o cualquier servidor compatible) y anthropic.
"""
import json
import os
import urllib.request

INSTRUCCION = ("Eres un analista cuantitativo. Lee el resumen diario de un sistema que genera y valida estrategias "
               "de trading intradía y comenta en español, en 5 líneas como máximo: qué cambió, qué estrategia preocupa "
               "y por qué. No inventes datos que no estén en el resumen.\n\n")


def _post(url, datos, cabeceras):
    req = urllib.request.Request(url, data=json.dumps(datos).encode(), headers={"Content-Type": "application/json", **cabeceras})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())


def comentar(texto, cfg):
    p = (cfg or {}).get("proveedor", "ninguno")
    if p in (None, "", "ninguno"):
        return None
    modelo = cfg.get("modelo")
    if not modelo:
        return "(IA configurada sin modelo: completa 'modelo' en minero.json)"
    clave = os.environ.get(cfg.get("clave_env", ""), "") if cfg.get("clave_env") else ""
    prompt = INSTRUCCION + texto
    try:
        if p == "ollama":
            r = _post((cfg.get("url") or "http://localhost:11434") + "/api/generate",
                      {"model": modelo, "prompt": prompt, "stream": False}, {})
            return r.get("response", "").strip()
        if p == "openai":
            r = _post((cfg.get("url") or "https://api.openai.com") + "/v1/chat/completions",
                      {"model": modelo, "messages": [{"role": "user", "content": prompt}]},
                      {"Authorization": f"Bearer {clave}"})
            return r["choices"][0]["message"]["content"].strip()
        if p == "anthropic":
            r = _post((cfg.get("url") or "https://api.anthropic.com") + "/v1/messages",
                      {"model": modelo, "max_tokens": 600, "messages": [{"role": "user", "content": prompt}]},
                      {"x-api-key": clave, "anthropic-version": "2023-06-01"})
            return "".join(b.get("text", "") for b in r.get("content", [])).strip()
    except Exception as e:
        return f"(la IA no respondió: {e})"
    return f"(proveedor desconocido: {p})"
