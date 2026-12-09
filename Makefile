.DEFAULT_GOAL := help
.PHONY: help install run check up update down restart logs status login confluence

# 컨테이너가 Config/와 Logs/에 쓸 수 있게 지금 사용자로 실행한다. (docker-compose.yml의 user)
# sudo make로 실행해도 root가 아니라 sudo를 부른 사용자로 맞춘다.
export BOT_UID := $(or $(SUDO_UID),$(shell id -u))
export BOT_GID := $(or $(SUDO_GID),$(shell id -g))

help: ## 명령 목록
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  make %-12s %s\n", $$1, $$2}'

install: ## 로컬 실행 준비 (.venv 생성, 패키지 설치)
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

run: ## 로컬에서 실행
	.venv/bin/python K-Drone/KMain.py

check: ## 타입 검사 (mypy 필요)
	cd K-Drone && mypy --strict --python-executable ../.venv/bin/python KMain.py App Ci Command Net Manager System Utils

up: ## Docker로 빌드하고 백그라운드 실행
	docker compose up -d --build

# 받기에 실패하면 여기서 멈춰 기존 서버가 계속 돈다. 받은 Makefile로 실행하려고 make를 다시 부른다.
update: ## 최신 코드를 받아 Docker를 다시 빌드하고 교체
	git pull --ff-only
	$(MAKE) up

down: ## Docker 중지
	docker compose down

restart: ## Docker 재시작 (config.json만 바꿨을 때)
	docker compose restart

logs: ## Docker 로그 보기
	docker compose logs -f

status: ## Docker 상태 보기
	docker compose ps

login: ## Docker의 제미나이(agy) 로그인, 처음 한 번
	mkdir -p Config/home
	docker compose run --rm slackbot agy

confluence: ## Docker의 Confluence 연결, 처음 한 번 (/mcp → atlassian → Authenticate)
	mkdir -p Config/home
	docker compose run --rm slackbot agy mcp add atlassian https://mcp.atlassian.com/v2/mcp
	docker compose run --rm slackbot agy
