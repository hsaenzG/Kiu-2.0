.PHONY: install install-dev lint typecheck test test-unit test-contract \
        build-lambda synth ci all clean

PYTHON      := python3
PIP         := pip3
CDK_DIR     := infra
LAMBDA_PKG  := build/lambda_package
LAMBDA_ARCH := manylinux2014_aarch64

install:
	$(PIP) install -e ".[infra]"

install-dev:
	$(PIP) install -e ".[dev,infra]"

# ---------------------------------------------------------------------------
# build-lambda: construye el paquete Lambda de forma deterministica.
# CI debe correr este target ANTES de `make synth`.
# El directorio resultante es leido por AgentStack via BUILD_LAMBDA_PKG.
# ---------------------------------------------------------------------------
build-lambda:
	@echo "==> Construyendo paquete Lambda en $(LAMBDA_PKG)..."
	@rm -rf $(LAMBDA_PKG)
	@mkdir -p $(LAMBDA_PKG)
	$(PIP) install \
		--quiet \
		--target $(LAMBDA_PKG) \
		--platform $(LAMBDA_ARCH) \
		--implementation cp \
		--python-version 3.12 \
		--only-binary=:all: \
		"strands-agents>=1.69.0" \
		"boto3>=1.38.0" \
		"mcp>=1.9.0" \
		"pydantic>=2.7.0" \
		"aws-lambda-powertools>=3.0.0" \
		"aws-xray-sdk>=2.12.0"
	@cp -r src/kiu $(LAMBDA_PKG)/kiu
	@echo "==> Paquete Lambda listo en $(LAMBDA_PKG)"

lint:
	ruff check src tests infra

typecheck:
	mypy src/kiu

test-unit:
	pytest tests/unit -v

test-contract:
	pytest tests/contract -v

test:
	pytest tests/unit tests/contract -v

# synth lee BUILD_LAMBDA_PKG para evitar reconstruir el paquete cada vez.
synth: build-lambda
	BUILD_LAMBDA_PKG=$(PWD)/$(LAMBDA_PKG) cd $(CDK_DIR) && cdk synth --all

ci: lint typecheck test synth

all: install-dev ci

clean:
	@rm -rf $(LAMBDA_PKG) build/ .mypy_cache .ruff_cache
	@find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@echo "==> Limpieza completa"
