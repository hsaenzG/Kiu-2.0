"""Entrypoint del paquete de AgentCore Runtime (despliegue por codigo).

Vive en la raiz del ZIP para que `kiu` sea importable. `make build-runtime`
copia este archivo junto con las dependencias y el codigo de `src/kiu`.
"""

from kiu.agent.runtime_app import app

if __name__ == "__main__":
    app.run()
