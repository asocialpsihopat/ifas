"""
DeepSeek Chunking Benchmark

Тестирует различные модели и провайдеров DeepSeek на OpenRouter
для оценки качества чанкинга ответов.
"""

import json
import subprocess
import time
import os
from dataclasses import dataclass, asdict
from typing import Optional, TextIO
from datetime import datetime
from pathlib import Path


# Глобальные настройки
LOG_FILE: TextIO | None = None
RETRY_ATTEMPTS = 3
RETRY_DELAY = 5  # секунд между попытками
DEFAULT_TIMEOUT = 180  # секунд на запрос (увеличено с 120)
LOGS_DIR = "output/logs"  # Директория для логов запросов


def set_log_file(log_path: str):
    """Устанавливает файл для логирования."""
    global LOG_FILE
    LOG_FILE = open(log_path, "a", encoding="utf-8")  # Append mode
    LOG_FILE.write(f"\n\nBenchmark session started: {datetime.now().isoformat()}\n")
    LOG_FILE.flush()


def close_log_file():
    """Закрывает файл логирования."""
    global LOG_FILE
    if LOG_FILE:
        LOG_FILE.write(f"Benchmark finished: {datetime.now().isoformat()}\n")
        LOG_FILE.close()
        LOG_FILE = None


def log(message: str, end: str = "\n", flush: bool = True):
    """Пишет сообщение в лог и консоль."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    log_line = f"[{timestamp}] {message}"
    print(log_line, end=end, flush=flush)
    if LOG_FILE:
        LOG_FILE.write(log_line + "\n")
        LOG_FILE.flush()


# ============ Data classes (must be defined before caching functions) ============


@dataclass
class TestResult:
    """Результат тестирования одной комбинации."""

    model: str
    provider: Optional[str]
    feedback_id: int
    chunks: list[dict]
    chunk_count: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    raw_cost: float
    cost_per_1k: float
    duration_ms: float = 0.0
    retries: int = 0
    error: Optional[str] = None
    request_log_path: Optional[str] = None
    response_log_path: Optional[str] = None
    status: str = "new"  # new, cached, success, error


@dataclass
class ModelInfo:
    """Информация о модели."""

    id: str
    is_reasoning: bool
    description: str


# ============ Кэширование результатов ============

CACHE_VERSION = 1


def get_cache_path(output_dir: str) -> Path:
    """Путь к файлу кэша."""
    return Path(output_dir) / "results_cache.json"


def load_cache(cache_path: Path) -> dict:
    """Загружает кэш из файла."""
    if not cache_path.exists():
        return {"version": CACHE_VERSION, "results": []}

    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            cache = json.load(f)

        if cache.get("version") != CACHE_VERSION:
            log(f"  [CACHE] Version mismatch, starting fresh cache")
            return {"version": CACHE_VERSION, "results": []}

        log(f"  [CACHE] Loaded {len(cache.get('results', []))} cached results")
        return cache
    except (json.JSONDecodeError, IOError) as e:
        log(f"  [CACHE] Error loading cache: {e}, starting fresh")
        return {"version": CACHE_VERSION, "results": []}


def save_cache(cache_path: Path, cache: dict):
    """Сохраняет кэш в файл."""
    try:
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except IOError as e:
        log(f"  [CACHE] Error saving cache: {e}")


def get_cached_result(
    cache: dict, model: str, provider: Optional[str], feedback_id: int
) -> Optional[TestResult]:
    """Находит результат в кэше."""
    provider_name = provider or "auto"
    for r in cache.get("results", []):
        if (
            r.get("model") == model
            and r.get("provider") == provider_name
            and r.get("feedback_id") == feedback_id
        ):
            if r.get("status") == "success":
                return TestResult(
                    model=r["model"],
                    provider=r.get("provider"),
                    feedback_id=r["feedback_id"],
                    chunks=r.get("chunks", []),
                    chunk_count=r.get("chunk_count", 0),
                    prompt_tokens=r.get("prompt_tokens", 0),
                    completion_tokens=r.get("completion_tokens", 0),
                    total_tokens=r.get("total_tokens", 0),
                    raw_cost=r.get("raw_cost", 0.0),
                    cost_per_1k=r.get("cost_per_1k", 0.0),
                    duration_ms=r.get("duration_ms", 0.0),
                    retries=r.get("retries", 0),
                    status="cached",
                )
    return None


def add_to_cache(cache: dict, result: TestResult, cache_path: Path):
    """Добавляет результат в кэш."""
    provider_name = result.provider or "auto"
    cache["results"] = [
        r
        for r in cache.get("results", [])
        if not (
            r.get("model") == result.model
            and r.get("provider") == provider_name
            and r.get("feedback_id") == result.feedback_id
        )
    ]

    cache["results"].append(
        {
            "model": result.model,
            "provider": result.provider,
            "feedback_id": result.feedback_id,
            "chunk_count": result.chunk_count,
            "chunks": result.chunks,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "total_tokens": result.total_tokens,
            "raw_cost": result.raw_cost,
            "cost_per_1k": result.cost_per_1k,
            "duration_ms": result.duration_ms,
            "retries": result.retries,
            "status": "error" if result.error else "success",
            "error": result.error,
            "timestamp": datetime.now().isoformat(),
        }
    )

    save_cache(cache_path, cache)


# ============ Конфигурация моделей ============

MODELS = [
    ModelInfo("deepseek/deepseek-chat", False, "DeepSeek V3 (basic)"),
    ModelInfo("deepseek/deepseek-chat-v3.1", False, "DeepSeek V3.1"),
    ModelInfo("deepseek/deepseek-chat-v3-0324", False, "DeepSeek V3 0324"),
    ModelInfo("deepseek/deepseek-v3.2", False, "DeepSeek V3.2"),
    ModelInfo("deepseek/deepseek-v3.2-exp", False, "DeepSeek V3.2 Exp"),
    ModelInfo("deepseek/deepseek-v3.1-terminus", False, "DeepSeek V3.1 Terminus"),
    ModelInfo("deepseek/deepseek-r1", True, "DeepSeek R1 (reasoning)"),
    ModelInfo("deepseek/deepseek-r1-0528", True, "DeepSeek R1 0528 (reasoning)"),
]

# Провайдеры (None = auto routing)
PROVIDERS = [
    None,  # Auto
    "deepinfra",
    "together",
    "hyperbolic",
    "fireworks",
    "anyscale",
    "nators-ai",
    "instinct",
    "lepton",
    "mistral",
    "novita",
    "openrouter",
    "sambaNova",
    "tensorzero",
    "neon",
    "cerebras",
]

# Системный промпт (тот же что в production)
SYSTEM_PROMPT = """Ты — эксперт по анализу обратной связи с фестивалей.
Твоя задача — обработать ответы респондентов фестиваля "Бессонница".
Все эти данные будут использоваться в RAG-системе и аналитическом интерфейсе организаторов.
Отвечай на русском языке.


### Задача
Разбей ответы респондентов на смысловые чанки и определи базовые характеристики каждого ответа.

### 1. Разбиение на чанки
Каждый чанк должен содержать одну законченную мысль, факт или описание одного события/проблемы.

**Правила:**
- **Одна тема — один чанк**. Если ответ содержит несколько разных аспектов, каждый аспект — отдельный чанк.
- **Перечисления разных объектов/понятий** разделяются на отдельные чанки. Исключение — только если элементы перечисления являются контекстными синонимами или тесно связанными эмоциональными характеристиками.
- **Дословное сохранение текста**. Текст чанка должен быть точной цитатой (с сохранением орфографии, пунктуации, опечаток). Не пересказывай, не обобщай.
- **Объединение связанных предложений**. Если несколько предложений развивают одну и ту же мысль, их можно оставить в одном чанке. Как только появляется переход к другой теме — начинай новый чанк.

### 2. Поля для каждого чанка
- **chunk_type**: тип ответа (vibe, praise, problem, solution, proposal)
- **text**: дословная цитата из ответа
- **sentiment**: числовая оценка от -1.0 до 1.0
- **topics**: массив тем (до 3)"""


def get_tool_schema():
    """Возвращает JSON schema для tool calling."""
    return {
        "type": "function",
        "function": {
            "name": "stage1_chunking",
            "description": "Выполняет базовое чанкирование отзывов",
            "parameters": {
                "type": "object",
                "properties": {
                    "feedbacks": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "feedback_id": {"type": "number"},
                                "chunks": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "chunk_type": {"type": "string"},
                                            "text": {"type": "string"},
                                            "sentiment": {"type": "number"},
                                            "topics": {
                                                "type": "array",
                                                "items": {"type": "string"},
                                            },
                                        },
                                        "required": ["chunk_type", "text", "sentiment", "topics"],
                                    },
                                },
                                "answers_basics": {"type": "object"},
                            },
                            "required": ["feedback_id", "chunks", "answers_basics"],
                        },
                    }
                },
                "required": ["feedbacks"],
            },
        },
    }


def make_api_request(
    model: str,
    messages: list,
    provider: Optional[str] = None,
    temperature: float = 0.3,
    timeout: int = DEFAULT_TIMEOUT,
    request_id: str = "",
    logs_dir: str = LOGS_DIR,
) -> tuple[dict, float]:
    """
    Выполняет API запрос к OpenRouter.

    Returns:
        tuple[dict, float]: (ответ от API, длительность в секундах)
    """
    os.makedirs(logs_dir, exist_ok=True)

    request = {
        "model": model,
        "messages": messages,
        "tools": [get_tool_schema()],
        "temperature": temperature,
        "max_tokens": 30000,
    }

    if provider:
        request["provider"] = {"order": [provider]}

    request_path = f"{logs_dir}/req_{request_id}.json"
    with open(request_path, "w") as f:
        json.dump(request, f, ensure_ascii=False, indent=2)

    start_time = time.time()

    try:
        result = subprocess.run(
            [
                "curl",
                "-s",
                "-X",
                "POST",
                "https://openrouter.ai/api/v1/chat/completions",
                "-H",
                f"Authorization: Bearer {os.environ.get('OPENROUTER_API_KEY', '')}",
                "-H",
                "Content-Type: application/json",
                "-d",
                f"@{request_path}",
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        duration = time.time() - start_time
        error_response = {"error": f"Timeout after {timeout}s (possible network issue)"}
        response_path = f"{logs_dir}/resp_{request_id}_timeout.txt"
        with open(response_path, "w") as f:
            f.write(f"Timeout after {timeout} seconds\n")
        log(f"  [TIMEOUT] Request timed out after {timeout}s (network issue?)")
        return error_response, duration

    duration = time.time() - start_time

    try:
        response = json.loads(result.stdout)
        response_path = f"{logs_dir}/resp_{request_id}.json"
        with open(response_path, "w") as f:
            json.dump(response, f, ensure_ascii=False, indent=2)

        log(
            f"  [LOG] Duration: {duration:.2f}s, Request: {request_path}, Response: {response_path}"
        )
        return response, duration
    except:
        error_response = {"error": f"Failed to parse response: {result.stdout[:200]}"}
        response_path = f"{logs_dir}/resp_{request_id}_error.txt"
        with open(response_path, "w") as f:
            f.write(result.stdout)
        log(f"  [LOG] Request: {request_path}, Response: PARSE ERROR - {response_path}")
        return error_response, duration


def run_single_test(
    model: ModelInfo,
    provider: Optional[str],
    feedback: dict,
    timeout: int = DEFAULT_TIMEOUT,
    request_id: str = "",
    retry_attempts: int = RETRY_ATTEMPTS,
    retry_delay: int = RETRY_DELAY,
    logs_dir: str = LOGS_DIR,
) -> TestResult:
    """Запускает один тест с retry логикой."""
    feedback_id = feedback.get("id", feedback.get("feedback_id", 0))
    provider_name = provider or "auto"

    # Формируем user content
    user_content = f"""Обработай отзывы. Верни данные через функцию stage1_chunking.

[{json.dumps(feedback, ensure_ascii=False)}]"""

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

    last_error = None
    total_duration = 0.0
    retries_count = 0

    for attempt in range(retry_attempts):
        if attempt > 0:
            retries_count += 1
            log(
                f"  [RETRY {attempt + 1}/{retry_attempts}] {model.id} + {provider_name} + FB-{feedback_id}"
            )
            time.sleep(retry_delay)

        response, duration = make_api_request(
            model.id,
            messages,
            provider,
            timeout=timeout,
            request_id=f"{request_id}_attempt{attempt + 1}",
            logs_dir=logs_dir,
        )
        total_duration += duration

        # Проверяем на ошибки (включая timeout)
        if "error" in response:
            last_error = response["error"]
            log(f"  [ERROR] {response['error'][:100]}")

            # Timeout требует retry
            if "timeout" in last_error.lower() and attempt < retry_attempts - 1:
                log(f"  [TIMEOUT] Will retry...")
                continue

            # Другие ошибки тоже retry если есть попытки
            if attempt < retry_attempts - 1:
                continue

            # Последняя попытка - сохраняем как ошибку
            break

        # Парсинг ответа
        try:
            usage = response.get("usage", {})
            prompt_tokens = usage.get("prompt_tokens", 0)
            completion_tokens = usage.get("completion_tokens", 0)
            total_tokens = usage.get("total_tokens", 0)
            raw_cost = usage.get("cost", 0.0)
            cost_per_1k = (raw_cost / total_tokens * 1000) if total_tokens > 0 else 0.0

            # Извлекаем chunks из tool_call
            msg = response["choices"][0].get("message", {})
            tool_calls = msg.get("tool_calls", [])

            if tool_calls:
                args = json.loads(tool_calls[0]["function"]["arguments"])
                feedbacks_result = args.get("feedbacks", [])

                if feedbacks_result:
                    chunks = feedbacks_result[0].get("chunks", [])
                else:
                    chunks = []
            else:
                chunks = []

            # Проверяем на 0 chunks - это тоже требует retry
            if len(chunks) == 0 and attempt < retry_attempts - 1:
                last_error = "0 chunks returned"
                log(f"  [ZERO CHUNKS] Retrying...")
                continue

            request_log = f"/tmp/benchmark_req_{request_id}_attempt{attempt + 1}.json"
            response_log = f"/tmp/benchmark_resp_{request_id}_attempt{attempt + 1}.json"

            return TestResult(
                model=model.id,
                provider=provider,
                feedback_id=feedback_id,
                chunks=chunks,
                chunk_count=len(chunks),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                raw_cost=raw_cost,
                cost_per_1k=cost_per_1k,
                duration_ms=total_duration * 1000,
                retries=retries_count,
                request_log_path=request_log,
                response_log_path=response_log,
            )

        except Exception as e:
            last_error = str(e)
            log(f"  [PARSE ERROR] {e}")
            continue

    # Все попытки исчерпаны
    request_log = f"/tmp/benchmark_req_{request_id}_attempt1.json"
    response_log = f"/tmp/benchmark_resp_{request_id}_attempt{retry_attempts}.json"

    return TestResult(
        model=model.id,
        provider=provider,
        feedback_id=feedback_id,
        chunks=[],
        chunk_count=0,
        prompt_tokens=0,
        completion_tokens=0,
        total_tokens=0,
        raw_cost=0.0,
        cost_per_1k=0.0,
        duration_ms=total_duration * 1000,
        retries=retries_count,
        request_log_path=request_log,
        response_log_path=response_log,
        error=last_error or "Max retries exceeded",
    )


def run_benchmark(
    test_feedbacks: list,
    models: list[ModelInfo],
    providers: list,
    output_path: str,
    log_path: str | None = None,
    retry_attempts: int = RETRY_ATTEMPTS,
    retry_delay: int = RETRY_DELAY,
    force: bool = False,
):
    """Запускает полное тестирование и генерирует HTML отчёт.

    Args:
        force: Если True - игнорирует кэш и запускает все тесты заново.
    """

    # Инициализируем логирование
    if log_path:
        set_log_file(log_path)
        log(
            f"Starting benchmark: {len(models)} models x {len(providers)} providers x {len(test_feedbacks)} feedbacks"
        )

    # Загружаем кэш
    output_dir = os.path.dirname(output_path) or "output"
    cache_path = get_cache_path(output_dir)
    cache = load_cache(cache_path) if not force else {"version": CACHE_VERSION, "results": []}

    if not force and cache.get("results"):
        log(f"  [CACHE] Found {len(cache['results'])} cached results")
        cached_count = sum(1 for r in cache["results"] if r.get("status") == "success")
        log(f"  [CACHE] {cached_count} successful results will be reused")

    # Создаём директорию для логов запросов
    logs_dir = os.path.join(os.path.dirname(output_path) or "output", "logs")
    os.makedirs(logs_dir, exist_ok=True)
    log(f"  [LOGS] Request/response logs will be saved to: {logs_dir}")

    results: list[TestResult] = []
    total_tests = len(models) * len(providers) * len(test_feedbacks)
    current_test = 0
    total_start_time = time.time()
    total_retries = 0
    failed_requests = []
    skipped_from_cache = 0

    print(f"Starting benchmark: {total_tests} tests")
    print(f"Models: {len(models)}, Providers: {len(providers)}, Feedbacks: {len(test_feedbacks)}")
    if retry_attempts > 1:
        print(f"Retry: {retry_attempts} attempts with {retry_delay}s delay")
    if log_path:
        print(f"Logging to: {log_path}")
    if not force and cache.get("results"):
        print(f"Cache: {cache_path}")
        print(f"  -> {skipped_from_cache} tests will be skipped from cache")
    print()

    try:
        for model in models:
            for provider in providers:
                for feedback in test_feedbacks:
                    current_test += 1
                    feedback_id = feedback.get("id", 0)
                    provider_name = provider or "auto"

                    # Проверяем кэш
                    cached_result = None
                    if not force:
                        cached_result = get_cached_result(cache, model.id, provider, feedback_id)

                    if cached_result:
                        # Используем закэшированный результат
                        cached_result.status = "cached"
                        results.append(cached_result)
                        skipped_from_cache += 1

                        log(
                            f"[{current_test}/{total_tests}] {model.id} + {provider_name} + FB-{feedback_id}...",
                            end=" ",
                            flush=True,
                        )
                        log(f"CACHED: {cached_result.chunk_count} chunks")
                        continue

                    log(
                        f"[{current_test}/{total_tests}] {model.id} + {provider_name} + FB-{feedback_id}...",
                        end=" ",
                        flush=True,
                    )

                    request_id = f"{current_test:04d}_{model.id.replace('/', '_')}_{provider_name}_{feedback_id}"

                    result = run_single_test(
                        model,
                        provider,
                        feedback,
                        request_id=request_id,
                        retry_attempts=retry_attempts,
                        retry_delay=retry_delay,
                        logs_dir=logs_dir,
                    )

                    total_retries += result.retries
                    result.status = "error" if result.error else "success"

                    if result.error:
                        log(f"ERROR: {result.error[:50]}...")
                        failed_requests.append(
                            {
                                "test": current_test,
                                "model": model.id,
                                "provider": provider_name,
                                "feedback_id": feedback_id,
                                "error": result.error,
                                "request_log": result.request_log_path,
                                "response_log": result.response_log_path,
                            }
                        )
                    else:
                        duration_str = f"{result.duration_ms / 1000:.2f}s"
                        retry_str = f" (retries: {result.retries})" if result.retries > 0 else ""
                        log(
                            f"OK: {result.chunk_count} chunks, ${result.raw_cost:.6f}, {duration_str}{retry_str}"
                        )

                    results.append(result)

                    # Сохраняем в кэш
                    add_to_cache(cache, result, cache_path)

                    # Rate limiting - пауза между запросами
                    time.sleep(1)

        # Итоговая статистика
        total_duration = time.time() - total_start_time
        total_errors = len(failed_requests)

        log(f"\n{'=' * 60}")
        log(f"Benchmark complete!")
        log(f"Total tests: {total_tests}")
        log(f"Skipped from cache: {skipped_from_cache}")
        log(f"Total time: {total_duration:.2f}s ({total_duration / 60:.1f} min)")
        log(f"Total retries: {total_retries}")
        log(f"Failed requests: {total_errors}")
        if failed_requests:
            log(f"Failed details logged to: {log_path}")
        log(f"{'=' * 60}")

        # Сохраняем информацию о failed requests
        if failed_requests:
            failed_log_path = output_path.replace(".html", "_failed.json")
            with open(failed_log_path, "w") as f:
                json.dump(
                    {
                        "failed_requests": failed_requests,
                        "summary": {
                            "total_tests": total_tests,
                            "total_duration_sec": total_duration,
                            "total_retries": total_retries,
                            "failed_count": total_errors,
                        },
                    },
                    f,
                    indent=2,
                )
            log(f"Failed requests log: {failed_log_path}")

        # Генерация HTML отчёта
        generate_html_report(
            results, test_feedbacks, models, providers, output_path, total_duration
        )

        print(f"\nReport saved to: {output_path}")
        if failed_requests:
            print(f"Failed requests log: {failed_log_path}")

    finally:
        # Закрываем логи
        if log_path:
            close_log_file()

    return results


def regenerate_report(
    cached_results: list,
    test_feedbacks: list,
    models: list[ModelInfo],
    providers: list,
    output_path: str,
) -> list:
    """Перегенерирует HTML-отчёт из кэша без API вызовов."""

    # Конвертируем кэш в TestResult
    results = []
    for r in cached_results:
        result = TestResult(
            model=r["model"],
            provider=r.get("provider"),
            feedback_id=r["feedback_id"],
            chunks=r.get("chunks", []),
            chunk_count=r.get("chunk_count", 0),
            prompt_tokens=r.get("prompt_tokens", 0),
            completion_tokens=r.get("completion_tokens", 0),
            total_tokens=r.get("total_tokens", 0),
            raw_cost=r.get("raw_cost", 0.0),
            cost_per_1k=r.get("cost_per_1k", 0.0),
            duration_ms=r.get("duration_ms", 0.0),
            retries=r.get("retries", 0),
            error=r.get("error"),
            status=r.get("status", "cached"),
        )
        results.append(result)

    log(f"Loaded {len(results)} results from cache")

    # Генерируем отчёт
    total_duration = sum(r.duration_ms for r in results) / 1000 if results else 0
    generate_html_report(results, test_feedbacks, models, providers, output_path, total_duration)

    return results


def retry_failed_requests(
    cache: dict,
    test_feedbacks: list,
    models: list[ModelInfo],
    providers: list,
    output_path: str,
    log_path: str | None = None,
    retry_attempts: int = RETRY_ATTEMPTS,
    retry_delay: int = RETRY_DELAY,
) -> list:
    """Перезапускает только зафейленные запросы из кэша."""

    # Инициализируем логирование
    if log_path:
        set_log_file(log_path)
        log(f"Retrying failed requests from cache")

    logs_dir = os.path.join(os.path.dirname(output_path) or "output", "logs")
    os.makedirs(logs_dir, exist_ok=True)

    # Находим failed requests
    failed_requests = [r for r in cache.get("results", []) if r.get("status") == "error"]

    if not failed_requests:
        log("No failed requests to retry")
        return []

    log(f"Found {len(failed_requests)} failed requests to retry")

    results = []
    total_retries = 0

    # Создаём lookup для feedbacks
    feedbacks_by_id = {fb.get("id"): fb for fb in test_feedbacks}

    # Создаём lookup для моделей
    models_by_id = {m.id: m for m in models}

    for failed in failed_requests:
        model_id = failed["model"]
        provider = failed.get("provider")
        feedback_id = failed["feedback_id"]

        # Находим модель и feedback
        model = models_by_id.get(model_id)
        feedback = feedbacks_by_id.get(feedback_id)

        if not model or not feedback:
            log(f"  [SKIP] Model or feedback not found: {model_id}, {feedback_id}")
            continue

        provider_name = provider or "auto"
        log(f"Retrying: {model_id} + {provider_name} + FB-{feedback_id}...", end=" ", flush=True)

        request_id = f"retry_{model.id.replace('/', '_')}_{provider_name}_{feedback_id}"

        result = run_single_test(
            model,
            provider,
            feedback,
            request_id=request_id,
            retry_attempts=retry_attempts,
            retry_delay=retry_delay,
            logs_dir=logs_dir,
        )

        total_retries += result.retries
        result.status = "error" if result.error else "success"
        results.append(result)

        # Обновляем кэш
        add_to_cache(cache, result, get_cache_path(os.path.dirname(output_path) or "output"))

        if result.error:
            log(f"ERROR: {result.error[:50]}...")
        else:
            duration_str = f"{result.duration_ms / 1000:.2f}s"
            retry_str = f" (retries: {result.retries})" if result.retries > 0 else ""
            log(
                f"OK: {result.chunk_count} chunks, ${result.raw_cost:.6f}, {duration_str}{retry_str}"
            )

        time.sleep(1)

    log(f"\nRetry complete. Retried: {len(results)}, Total retries: {total_retries}")

    # Перегенерируем отчёт
    all_results = []
    for r in cache.get("results", []):
        all_results.append(
            TestResult(
                model=r["model"],
                provider=r.get("provider"),
                feedback_id=r["feedback_id"],
                chunks=r.get("chunks", []),
                chunk_count=r.get("chunk_count", 0),
                prompt_tokens=r.get("prompt_tokens", 0),
                completion_tokens=r.get("completion_tokens", 0),
                total_tokens=r.get("total_tokens", 0),
                raw_cost=r.get("raw_cost", 0.0),
                cost_per_1k=r.get("cost_per_1k", 0.0),
                duration_ms=r.get("duration_ms", 0.0),
                retries=r.get("retries", 0),
                error=r.get("error"),
                status=r.get("status", "cached"),
            )
        )

    total_duration = sum(r.duration_ms for r in all_results) / 1000 if all_results else 0
    generate_html_report(
        all_results, test_feedbacks, models, providers, output_path, total_duration
    )

    if log_path:
        close_log_file()

    return results


def generate_html_report(
    results: list[TestResult],
    test_feedbacks: list,
    models: list[ModelInfo],
    providers: list,
    output_path: str,
    total_duration: float = 0.0,
):
    """Генерирует HTML отчёт."""

    # Группируем результаты
    results_by_model_provider = {}
    for result in results:
        key = (result.model, result.provider)
        if key not in results_by_model_provider:
            results_by_model_provider[key] = {}
        results_by_model_provider[key][result.feedback_id] = result

    # Максимальное количество chunks для нормализации цветов
    max_chunks = max(r.chunk_count for r in results if not r.error) if results else 1
    min_chunks = min(r.chunk_count for r in results if not r.error) if results else 0

    # Статистика
    total_tests = len(results)
    total_errors = sum(1 for r in results if r.error)
    total_retries = sum(r.retries for r in results)
    total_cost = sum(r.raw_cost for r in results)
    avg_duration = sum(r.duration_ms for r in results) / len(results) if results else 0

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>DeepSeek Chunking Benchmark</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 20px; background: #f5f5f5; }}
        h1 {{ color: #333; }}
        h2 {{ color: #555; margin-top: 40px; border-bottom: 2px solid #ddd; padding-bottom: 10px; }}
        h3 {{ color: #666; margin-top: 30px; }}
        
        .summary-stats {{ display: flex; gap: 20px; background: white; padding: 20px; border-radius: 8px; margin: 20px 0; }}
        .stat-item {{ text-align: center; }}
        .stat-value {{ font-size: 24px; font-weight: bold; color: #333; }}
        .stat-label {{ font-size: 12px; color: #666; }}
        
        .summary-table {{ width: 100%; border-collapse: collapse; background: white; margin: 20px 0; font-size: 12px; }}
        .summary-table th, .summary-table td {{ border: 1px solid #ddd; padding: 8px; text-align: center; }}
        .summary-table th {{ background: #f0f0f0; position: sticky; top: 0; }}
        .summary-table tr:hover {{ background: #fafafa; }}
        .summary-table tr {{ cursor: pointer; }}
        .summary-table tr.clickable-row {{ cursor: pointer; }}
        .summary-table tr.clickable-row:hover {{ background: #e3f2fd; }}
        
        .chunks-cell {{ font-weight: bold; }}
        .chunks-good {{ background: #d4edda; color: #155724; }}
        .chunks-medium {{ background: #fff3cd; color: #856404; }}
        .chunks-bad {{ background: #f8d7da; color: #721c24; }}
        
        .error-cell {{ color: #dc3545; font-size: 10px; }}
        .cost-cell {{ font-size: 11px; }}
        .duration-cell {{ font-size: 11px; color: #666; }}
        .retry-cell {{ font-size: 10px; color: #856404; }}
        
        .model-block {{ background: white; border: 1px solid #ddd; margin: 20px 0; padding: 20px; border-radius: 8px; }}
        .model-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }}
        .model-title {{ font-size: 18px; font-weight: bold; color: #333; }}
        .model-meta {{ color: #666; font-size: 12px; }}
        
        .feedback-block {{ background: #f9f9f9; border: 1px solid #eee; margin: 15px 0; padding: 15px; border-radius: 4px; }}
        .feedback-title {{ font-weight: bold; margin-bottom: 10px; color: #333; }}
        .feedback-stats {{ font-size: 12px; color: #666; margin-bottom: 10px; }}
        
        .chunks-list {{ margin: 0; padding-left: 20px; }}
        .chunk-item {{ margin: 8px 0; padding: 5px 10px; border-left: 3px solid #007bff; background: white; }}
        .chunk-type {{ font-weight: bold; color: #0056b3; font-size: 12px; }}
        .chunk-text {{ color: #333; margin-top: 3px; }}
        .chunk-meta {{ font-size: 11px; color: #666; margin-top: 3px; }}
        
        .nav {{ background: white; padding: 15px; margin-bottom: 20px; border-radius: 8px; border: 1px solid #ddd; }}
        .nav a {{ margin-right: 20px; color: #007bff; text-decoration: none; }}
        .nav a:hover {{ text-decoration: underline; }}
        
        .toc {{ background: white; padding: 20px; margin: 20px 0; border-radius: 8px; border: 1px solid #ddd; }}
        .toc ul {{ columns: 3; }}
        .toc li {{ margin: 5px 0; }}
        
        .legend {{ display: flex; gap: 20px; margin: 20px 0; font-size: 12px; }}
        .legend-item {{ display: flex; align-items: center; gap: 5px; }}
        .legend-color {{ width: 20px; height: 15px; border-radius: 3px; }}
        
        .timestamp {{ color: #999; font-size: 11px; }}
        
        .failed-log {{ background: #fff3cd; border: 1px solid #ffc107; padding: 15px; margin: 20px 0; border-radius: 8px; }}
        .failed-log a {{ color: #856404; }}
    </style>
</head>
<body>
    <div class="nav">
        <a href="#summary">Сводная таблица</a>
        <a href="#models">Детали по моделям</a>
    </div>
    
    <h1>DeepSeek Chunking Benchmark</h1>
    <p class="timestamp">Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
    
    <div class="summary-stats">
        <div class="stat-item">
            <div class="stat-value">{total_tests}</div>
            <div class="stat-label">Total Tests</div>
        </div>
        <div class="stat-item">
            <div class="stat-value">{total_duration / 60:.1f}m</div>
            <div class="stat-label">Total Time</div>
        </div>
        <div class="stat-item">
            <div class="stat-value">{total_retries}</div>
            <div class="stat-label">Total Retries</div>
        </div>
        <div class="stat-item">
            <div class="stat-value">{total_errors}</div>
            <div class="stat-label">Failed</div>
        </div>
        <div class="stat-item">
            <div class="stat-value">${total_cost:.4f}</div>
            <div class="stat-label">Total Cost</div>
        </div>
        <div class="stat-item">
            <div class="stat-value">{avg_duration / 1000:.1f}s</div>
            <div class="stat-label">Avg Duration</div>
        </div>
    </div>
    
    <div class="legend">
        <div class="legend-item">
            <div class="legend-color" style="background: #d4edda;"></div>
            <span>High chunking ({max_chunks} chunks)</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background: #fff3cd;"></div>
            <span>Medium chunking</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background: #f8d7da;"></div>
            <span>Low chunking ({min_chunks} chunks)</span>
        </div>
    </div>
    
    <h2 id="summary">Сводная таблица</h2>
    <table class="summary-table">
        <thead>
            <tr>
                <th>Model</th>
                <th>Provider</th>
                <th>Type</th>
                <th>FB-{test_feedbacks[0].get("id")}</th>
                <th>FB-{test_feedbacks[1].get("id")}</th>
                <th>FB-{test_feedbacks[2].get("id")}</th>
                <th>Total Chunks</th>
                <th>Tokens</th>
                <th>Cost</th>
                <th>Avg Duration</th>
                <th>Retries</th>
            </tr>
        </thead>
        <tbody>
"""

    # Заполняем таблицу
    for model in models:
        for provider in providers:
            key = (model.id, provider)
            row_results = results_by_model_provider.get(key, {})

            # Пропускаем если нет результатов
            if not row_results:
                continue

            # Собираем статистику
            chunk_counts = []
            total_prompt = 0
            total_completion = 0
            total_cost = 0.0
            total_duration = 0.0
            total_retries = 0
            errors = []
            valid_count = 0

            for fb in test_feedbacks:
                fb_id = fb.get("id")
                r = row_results.get(fb_id)
                if r:
                    if r.error:
                        errors.append(f"FB-{fb_id}: {r.error[:20]}")
                    else:
                        chunk_counts.append(r.chunk_count)
                        total_prompt += r.prompt_tokens
                        total_completion += r.completion_tokens
                        total_cost += r.raw_cost
                        total_duration += r.duration_ms
                        total_retries += r.retries
                        valid_count += 1
                else:
                    chunk_counts.append(0)

            total_chunks = sum(chunk_counts)
            total_tokens = total_prompt + total_completion
            avg_duration = (total_duration / valid_count / 1000) if valid_count > 0 else 0

            # Цвет ячейки chunks
            avg_chunks = (
                total_chunks / len([c for c in chunk_counts if c > 0]) if chunk_counts else 0
            )
            if avg_chunks >= max_chunks * 0.8:
                chunks_class = "chunks-good"
            elif avg_chunks >= max_chunks * 0.5:
                chunks_class = "chunks-medium"
            else:
                chunks_class = "chunks-bad"

            provider_name = provider or "auto"

            # Определяем тип
            type_icon = "🔢" if model.is_reasoning else "💬"
            type_text = "Reasoning" if model.is_reasoning else "Chat"

            # Anchor ID для навигации
            anchor_id = f"{model.id.replace('/', '-')}-{provider_name}".lower()

            html += f"""            <tr class="clickable-row" onclick="window.location='#{anchor_id}'" title="Click to view details">
                <td>{model.id.replace("deepseek/", "")}</td>
                <td>{provider_name}</td>
                <td>{type_icon} {type_text}</td>
"""

            for i, fb in enumerate(test_feedbacks):
                fb_id = fb.get("id")
                r = row_results.get(fb_id)
                if r and r.error:
                    html += f"""                <td class="error-cell" title="{r.error}">ERR</td>
"""
                elif r:
                    html += f"""                <td class="chunks-cell {chunks_class}">{r.chunk_count}</td>
"""
                else:
                    html += f"""                <td>-</td>
"""

            cost_str = f"${total_cost:.6f}"
            duration_str = f"{avg_duration:.1f}s"
            html += f"""                <td class="chunks-cell {chunks_class}">{total_chunks}</td>
                <td class="cost-cell">{total_prompt}/{total_completion}/{total_tokens}</td>
                <td class="cost-cell">{cost_str}</td>
                <td class="duration-cell">{duration_str}</td>
                <td class="retry-cell">{total_retries}</td>
            </tr>
"""

    html += """        </tbody>
    </table>
    
    <h2 id="models">Детали по моделям</h2>
    <div class="toc">
        <strong>Содержание:</strong>
        <ul>
"""

    for model in models:
        html += f'            <li><a href="#{model.id.replace("/", "-")}">{model.id}</a></li>\n'

    html += """        </ul>
    </div>
"""

    # Детали по каждой модели
    for model in models:
        html += f"""
    <div class="model-block" id="{model.id.replace("/", "-")}">
        <div class="model-header">
            <div>
                <div class="model-title">{model.id}</div>
                <div class="model-meta">{model.description} | {"Reasoning" if model.is_reasoning else "Chat"} model</div>
            </div>
        </div>
"""

        for provider in providers:
            key = (model.id, provider)
            row_results = results_by_model_provider.get(key, {})

            if not row_results:
                continue

            provider_name = provider or "auto"
            anchor_id = f"{model.id.replace('/', '-')}-{provider_name}".lower()

            html += f"""
        <h3 id="{anchor_id}">Provider: {provider_name}</h3>
"""

            for fb in test_feedbacks:
                fb_id = fb.get("id")
                r = row_results.get(fb_id)

                if not r:
                    continue

                html += f"""
        <div class="feedback-block">
            <div class="feedback-title">Feedback #{fb_id}</div>
"""

                if r.error:
                    html += f'            <p class="error-cell">Error: {r.error}</p>\n'
                    if r.request_log_path:
                        html += f'            <p class="error-cell">Request log: {r.request_log_path}</p>\n'
                    if r.response_log_path:
                        html += f'            <p class="error-cell">Response log: {r.response_log_path}</p>\n'
                else:
                    # Статистика
                    retry_info = f" | Retries: {r.retries}" if r.retries > 0 else ""
                    model_short = r.model.replace("deepseek/", "")
                    html += f"""            <div class="feedback-stats">
                <strong>{model_short}</strong> + <strong>{provider_name}</strong> |
                Chunks: <strong>{r.chunk_count}</strong> | 
                Tokens: {r.prompt_tokens}/{r.completion_tokens}/{r.total_tokens} |
                Cost: ${r.raw_cost:.6f} |
                Duration: {r.duration_ms / 1000:.2f}s{retry_info}
            </div>
            
            <div class="chunks-list">
"""

                    # Chunks
                    chunk_types_count = {}
                    for chunk in r.chunks:
                        ctype = chunk.get("chunk_type", "unknown")
                        chunk_types_count[ctype] = chunk_types_count.get(ctype, 0) + 1

                        ctext = chunk.get("text", "")
                        csentiment = chunk.get("sentiment", 0)
                        ctopics = ", ".join(chunk.get("topics", [])[:3])

                        # Цвет по типу
                        type_colors = {
                            "vibe": "#6f42c1",
                            "praise": "#28a745",
                            "problem": "#dc3545",
                            "solution": "#007bff",
                            "proposal": "#fd7e14",
                        }
                        border_color = type_colors.get(ctype, "#6c757d")

                        html += f"""                <div class="chunk-item" style="border-left-color: {border_color};">
                    <div class="chunk-type">[{ctype}] ({ctopics})</div>
                    <div class="chunk-text">{ctext}</div>
                    <div class="chunk-meta">sentiment: {csentiment}</div>
                </div>
"""

                    html += """            </div>
            
            <div class="feedback-stats">
                <strong>Summary by type:</strong> 
"""

                    for ctype, count in sorted(chunk_types_count.items()):
                        html += f" {ctype}: {count};"

                    html += """
            </div>
"""

                html += """        </div>
"""

        html += """    </div>
"""

    html += """
</body>
</html>
"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)


if __name__ == "__main__":
    # Загрузка тестовых данных
    with open("test_data.json", "r") as f:
        test_feedbacks = json.load(f)

    print(f"Loaded {len(test_feedbacks)} test feedbacks")
    for fb in test_feedbacks:
        print(f"  - Feedback #{fb['id']}")

    # Запуск тестирования
    output_path = "output/report.html"
    log_path = "output/benchmark.log"
    os.makedirs("output", exist_ok=True)

    results = run_benchmark(
        test_feedbacks=test_feedbacks,
        models=MODELS,
        providers=PROVIDERS,
        output_path=output_path,
        log_path=log_path,
        retry_attempts=3,
        retry_delay=5,
    )

    print(f"\nDone! Report saved to {output_path}")
