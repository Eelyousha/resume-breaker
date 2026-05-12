# Resume Helper

AI-агент для адаптации резюме под конкретную вакансию. 
На основе информации о кандидате и описания вакансии генерирует 
tailored-резюме в формате LaTeX (Jake's Resume) и компилирует его в PDF.

## Архитектура

```
resume-helper/
├── core/                    # Ядро, независимое от интерфейса
│   ├── config.py           # Конфигурация из .env (LLM, Qdrant)
│   ├── agent.py            # LangChain-агент
│   ├── llm.py              # Клиент OpenRouter/Ollama (LangChain ChatOpenAI)
│   ├── knowledge_base.py   # Markdown + Qdrant
│   ├── resume_builder.py   # Сборка LaTeX из шаблона
│   └── models.py           # Модели данных
├── interfaces/             # Сменные интерфейсы
│   ├── base.py             # Abstract BaseInterface
│   ├── cli.py              # CLI
│   ├── telegram/bot.py     # Telegram-бот
│   └── tui/app.py          # TUI на Textual
├── scripts/
│   ├── vectorize.py        # Векторизация MD → Qdrant
│   └── compile_latex.py    # Компиляция LaTeX через Docker
├── data/
│   ├── base_resume.md      # Базовая информация о кандидате
│   └── output/             # Сгенерированные резюме
├── skills/
│   ├── agents.md           # Инструкции агенту
│   └── resume_template.md  # Описание шаблона
└── docker-compose.yml      # Qdrant
```

### Data flow

1. На вход подаётся ссылка на вакансию или текст описания
2. Агент парсит вакансию через LLM (структурированные требования)
3. Поиск релевантных фактов в Qdrant (или fallback: keyword search)
4. Выявление пробелов между требованиями и фактами
5. Уточняющие вопросы пользователю (с предложениями от LLM)
6. Генерация LaTeX через LLM с учётом шаблона
7. Сохранение .tex и компиляция в .pdf через Docker (texlive)

## Быстрый старт

### 1. Установка

```bash
git clone <repo>
cd resume-helper
pip install -r requirements.txt
```

### 2. Настройка

Скопируйте `.env.example` в `.env`:

```bash
cp .env.example .env
```

Отредактируйте `.env` под свой сценарий:

**OpenRouter (облако, по умолчанию):**
```env
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-v1-...
```

**Ollama (локально):**
```env
LLM_PROVIDER=ollama
LLM_MODEL=llama3.2
OLLAMA_BASE_URL=http://localhost:11434/v1
```

### 3. Запуск

**CLI:**
```bash
python interfaces/cli.py "https://hh.ru/vacancy/123456"
# или из stdin:
echo "текст вакансии" | python interfaces/cli.py
```

**Telegram-бот:**
```bash
python interfaces/telegram/bot.py
```

**TUI (Textual):**
```bash
python interfaces/tui/app.py
```

### 4. Компиляция PDF

```bash
# Через скрипт
python scripts/compile_latex.py data/output/resume.tex

# Или вручную через Docker
docker run --rm -v $(pwd)/data/output:/data texlive/texlive:latest pdflatex /data/resume.tex
```

### 5. Векторизация в Qdrant (опционально)

```bash
docker compose up -d
python scripts/vectorize.py
```

## Конфигурация

Все параметры задаются через `.env` (смотри `.env.example`).
Файл автоматически загружается из `core/config.py` через `python-dotenv`.

### Пресеты провайдеров

**OpenRouter** (облачные модели):
| Переменная | По умолчанию | Описание |
|---|---|---|
| `LLM_PROVIDER` | `openrouter` | Провайдер |
| `OPENROUTER_API_KEY` | — | API-ключ OpenRouter |
| `LLM_MODEL` | `openrouter/anthropic/claude-3.5-sonnet` | Модель |
| `LLM_TEMPERATURE` | `0.2` | Температура генерации |

**Ollama** (локальные модели):
| Переменная | По умолчанию | Описание |
|---|---|---|
| `LLM_PROVIDER` | `ollama` | Провайдер |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | Адрес Ollama |
| `LLM_MODEL` | `llama3.2` | Модель (должна быть скачана: `ollama pull llama3.2`) |
| `OLLAMA_API_KEY` | — | Обычно не нужен для локальной Ollama |

Любой параметр можно переопределить через CLI:
```bash
python interfaces/cli.py --provider ollama --model llama3.2 "https://..."
```

## Шаблон

По умолчанию используется `resume_template.tex` (Jake's Resume).
Вы можете заменить его на свой — главное, чтобы сохранились кастомные команды 
(`\resumeSubheading`, `\resumeItem`, `\section`, и т.д.).

## Интерфейсы

Проект спроектирован так, что добавление нового интерфейса требует только:
1. Создать класс, наследующий `BaseInterface`
2. Реализовать `ask_user()` и `run()`
3. Всё остальное берёт на себя `ResumeAgent` из `core`
