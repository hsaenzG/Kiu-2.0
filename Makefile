.PHONY: install install-dev lint typecheck test test-unit test-contract \
        build-runtime build-proxy build-stream build synth ci all clean

PYTHON       := python3
PIP          := pip3
CDK_DIR      := infra
RUNTIME_PKG  := build/runtime_package
PROXY_PKG    := build/proxy_package
PKG_ARCH     := manylinux2014_aarch64

install:
	$(PIP) install -e ".[infra]"

install-dev:
	$(PIP) install -e ".[dev,infra]"

# ---------------------------------------------------------------------------
# build-runtime: ZIP de AgentCore Runtime (despliegue por codigo, ARM64, <250 MB).
# Contiene el agente Strands + dependencias. En la raiz van dos entrypoints:
# main.py (agente, KiuAgent) y mcp_main.py (servidor MCP, KiuMcp).
# ---------------------------------------------------------------------------
build-runtime:
	@echo "==> Construyendo paquete de Runtime en $(RUNTIME_PKG)..."
	@rm -rf $(RUNTIME_PKG)
	@mkdir -p $(RUNTIME_PKG)
	$(PIP) install \
		--quiet \
		--target $(RUNTIME_PKG) \
		--platform $(PKG_ARCH) \
		--implementation cp \
		--python-version 3.12 \
		--only-binary=:all: \
		"strands-agents>=1.69.0" \
		"bedrock-agentcore>=1.30.0" \
		"boto3>=1.44.0" \
		"mcp>=2.0.0" \
		"pydantic>=2.7.0"
	@cp -r src/kiu $(RUNTIME_PKG)/kiu
	@cp runtime/main.py runtime/mcp_main.py $(RUNTIME_PKG)/
	@find $(RUNTIME_PKG) -name __pycache__ -prune -exec rm -rf {} +
	@chmod -R a+rX $(RUNTIME_PKG)
	@echo "==> Runtime listo: $$(du -sh $(RUNTIME_PKG) | cut -f1)"

# build-stream: bundle esbuild de la Lambda Node con streaming (services/chat-stream).
build-stream:
	@cd services/chat-stream && npm ci --silent && npm test --silent && npm run build --silent
	@echo "==> Lambda de streaming lista: services/chat-stream/dist"

# ---------------------------------------------------------------------------
# build-proxy: paquete ligero de la Lambda proxy (sin Strands).
# Incluye boto3 reciente porque el cliente bedrock-agentcore no viene en todos
# los runtimes de Lambda.
# ---------------------------------------------------------------------------
build-proxy:
	@echo "==> Construyendo paquete de la Lambda proxy en $(PROXY_PKG)..."
	@rm -rf $(PROXY_PKG)
	@mkdir -p $(PROXY_PKG)
	$(PIP) install \
		--quiet \
		--target $(PROXY_PKG) \
		--platform $(PKG_ARCH) \
		--implementation cp \
		--python-version 3.12 \
		--only-binary=:all: \
		"boto3>=1.44.0" \
		"pydantic>=2.7.0" \
		"aws-lambda-powertools>=3.0.0" \
		"aws-xray-sdk>=2.12.0"
	@cp -r src/kiu $(PROXY_PKG)/kiu
	@find $(PROXY_PKG) -name __pycache__ -prune -exec rm -rf {} +
	@echo "==> Proxy listo: $$(du -sh $(PROXY_PKG) | cut -f1)"

build: build-runtime build-proxy build-stream

lint:
	ruff check src tests infra runtime

typecheck:
	mypy src/kiu

test-unit:
	pytest tests/unit -v

test-contract:
	pytest tests/contract -v

test:
	pytest tests/unit tests/contract -v

# synth lee los paquetes ya construidos (BUILD_RUNTIME_PKG / BUILD_PROXY_PKG).
synth: build
	cd $(CDK_DIR) && BUILD_RUNTIME_PKG=$(CURDIR)/$(RUNTIME_PKG) BUILD_PROXY_PKG=$(CURDIR)/$(PROXY_PKG) cdk synth --all

ci: lint typecheck test synth

all: install-dev ci

clean:
	@rm -rf build/ .mypy_cache .ruff_cache
	@find . -type d -name __pycache__ -not -path "./.venv/*" -exec rm -rf {} + 2>/dev/null || true
	@echo "==> Limpieza completa"
