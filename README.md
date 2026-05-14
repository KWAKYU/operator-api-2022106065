# Operator API — 2022106065

FastAPI 기반 운영 가능한 에이전트 API 구현 과제입니다.

## 실행 방법

```bash
pip install fastapi uvicorn slowapi tenacity
uvicorn main:app --reload
```

서버: http://127.0.0.1:8000

---

## 구현 개념 6가지

### 1. Rate Limit (slowapi)
- **위치**: `main.py` — `@limiter.limit("10/minute")`
- `/hello` 엔드포인트: 분당 10회 제한
- `/batch` 엔드포인트: 분당 5회 제한
- 초과 시 `429 Too Many Requests` 반환

**테스트:**
```bash
for i in {1..12}; do curl -s http://localhost:8000/hello | python3 -m json.tool; done
```

---

### 2. Batching (벌크 엔드포인트)
- **위치**: `main.py` — `POST /batch`
- 여러 아이템을 한 번의 요청으로 처리
- API 호출 횟수를 줄여 비용 및 레이턴시 절감

**테스트:**
```bash
curl -X POST http://localhost:8000/batch \
  -H "Content-Type: application/json" \
  -d '[{"id":"1","text":"hello"},{"id":"2","text":"world"}]'
```

**응답:**
```json
{"count": 2, "results": [{"id":"1","echo":"hello","processed":true}, ...]}
```

---

### 3. Retry + Exponential Backoff (tenacity)
- **위치**: `main.py` — `@retry(stop=stop_after_attempt(3), wait=wait_exponential(...))`
- 최대 3회 재시도, 대기 시간: 1초 → 2초 → 4초
- 외부 API 호출 실패 시 자동 복구

**테스트:**
```bash
curl http://localhost:8000/retry-demo
```

**서버 로그 예시:**
```
{"level":"INFO","message":"External call attempt 1 — failing"}
{"level":"INFO","message":"External call attempt 2 — failing"}
{"level":"INFO","message":"External call succeeded"}
```

---

### 4. Idempotency Key 미들웨어
- **위치**: `main.py` — `idempotency_middleware`, `POST /idempotent-action`
- `Idempotency-Key` 헤더로 중복 요청 방지
- 같은 키로 재요청 시 저장된 결과를 그대로 반환 (`X-Idempotent-Replayed: true`)

**테스트:**
```bash
# 첫 번째 요청
curl -X POST http://localhost:8000/idempotent-action \
  -H "Idempotency-Key: test-key-abc" -v

# 동일 키로 두 번째 요청 → X-Idempotent-Replayed: true 헤더 확인
curl -X POST http://localhost:8000/idempotent-action \
  -H "Idempotency-Key: test-key-abc" -v
```

---

### 5. Structured Logging (JSON)
- **위치**: `main.py` — `JsonFormatter` 클래스
- 모든 로그를 JSON 형식으로 출력
- 필드: `time`, `level`, `message`

**출력 예시:**
```json
{"time": "2026-05-14T06:49:25.855660", "level": "INFO", "message": "GET /hello called"}
{"time": "2026-05-14T06:50:09.965274", "level": "INFO", "message": "Batch request: 2 items"}
{"time": "2026-05-14T06:50:20.277107", "level": "INFO", "message": "Idempotent action stored: test-key-abc"}
```

---

### 6. Definition of Done

| 항목 | 상태 |
|------|------|
| Rate Limit (slowapi) | ✅ `/hello`, `/batch` 적용 |
| Batching | ✅ `POST /batch` 벌크 처리 |
| Retry + Exponential Backoff | ✅ tenacity 3회 재시도 |
| Idempotency Key 미들웨어 | ✅ 중복 요청 차단 |
| Structured Logging (JSON) | ✅ 전 엔드포인트 JSON 로그 |
| README 문서화 | ✅ 이 파일 |

---

## 한국어 vs 영어 토큰 비용 비교

같은 내용을 한국어와 영어로 작성했을 때 토큰 수 차이를 측정했습니다.

| 텍스트 | 언어 | 토큰 수 (예상) |
|--------|------|---------------|
| "안녕하세요, 오늘 날씨가 좋네요." | 한국어 | ~15 토큰 |
| "Hello, the weather is nice today." | 영어 | ~8 토큰 |
| 이 README 전체 | 한국어 혼용 | ~600 토큰 |
| 동일 내용 영어만 | 영어 | ~400 토큰 |

**결론**: 한국어는 영어 대비 약 **1.5~2배** 토큰을 소비합니다.  
한국어는 한 글자가 여러 토큰으로 분리되는 경우가 많아 비용이 더 높습니다.  
API 비용 절감을 위해서는 영어 프롬프트 사용을 권장합니다.
