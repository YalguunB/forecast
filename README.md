# Борлуулалтын эрэлтийг таамаглах систем

Борлуулалтын түүхэн өгөгдлөөс бараа, салбар бүрийн ирэх 12 сарын эрэлтийг таамагладаг вэб систем.
Гурван хэсэгтэй:

- **API** (`backend`): FastAPI. Нэвтрэлт, өгөгдөл оруулах, тайлан зэрэг бүх хүсэлтийг хүлээж авна.
- **Worker** (`backend`): дараалалд орсон хүнд ажлыг (импорт, таамаглал) ар талд нь тооцно. Worker асаагүй бол
  таамаглал «Тооцоолол хүлээгдэж байна» дээр зогсоно.
- **Вэб** (`frontend`): React. Хөтчөөр нээгдэх хэрэглэгчийн интерфейс.

Өгөгдөл PostgreSQL 16-д хадгалагдана.

## 1. Шаардлагатай програм

| Програм | Хувилбар | Шалгах тушаал |
|---|---|---|
| Python | 3.12 буюу түүнээс дээш (3.13 дээр туршсан) | `python --version` |
| Node.js | 20 буюу түүнээс дээш | `node --version` |
| PostgreSQL | 16 | `psql --version` |

Windows дээр PostgreSQL-ийг суулгахдаа `postgres` хэрэглэгчийн нууц үгээ тэмдэглэж аваарай. `psql` тушаал ажиллахгүй
бол `C:\Program Files\PostgreSQL\16\bin`-ийг PATH-д нэмнэ.

## 2. Өгөгдлийн сан үүсгэх (нэг удаа)

Систем хоёр хэрэглэгчээр холбогдоно: `fc_owner` хүснэгт үүсгэж өөрчилнө, `fc_app`-ийг API болон worker ашиглана.
`postgres` хэрэглэгчээр нэвтэрч (`psql -U postgres`) дараах SQL-ийг ажиллуулна. Нууц үгийг өөрийнхөөрөө сольж болно,
доорх бүх жишээнд `owner`, `app` гэж бичсэн.

```sql
CREATE ROLE fc_owner LOGIN PASSWORD 'owner';
CREATE ROLE fc_app   LOGIN PASSWORD 'app' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE forecast OWNER fc_owner;
REVOKE ALL ON DATABASE forecast FROM PUBLIC;
GRANT CONNECT ON DATABASE forecast TO fc_app;
\c forecast
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

## 3. Backend суулгах (нэг удаа)

Төслийн үндсэн хавтаснаас:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate              # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Хүснэгтүүдийг үүсгэнэ (шинэ хувилбар татсан бүрдээ дахин ажиллуулна, өмнө нь хийсэн алхмыг алгасдаг):

```bash
# Linux, macOS
OWNER_DATABASE_URL=postgresql://fc_owner:owner@localhost:5432/forecast python -m fcsys.migrate
```

```powershell
# Windows PowerShell
$env:OWNER_DATABASE_URL="postgresql://fc_owner:owner@localhost:5432/forecast"
python -m fcsys.migrate
```

Амжилттай бол `applied 001_schema.sql` … `applied 010_stockout_est.sql` гэж хэвлэнэ.

## 4. Системийг асаах

Гурван тусдаа терминал нээнэ. API болон worker-ийн терминалд эхлээд virtualenv-ээ идэвхжүүлж
(`source .venv/bin/activate` эсвэл `.venv\Scripts\Activate.ps1`), орчны хувьсагчийг тохируулна.

| Хувьсагч | Утга | Тайлбар |
|---|---|---|
| `DATABASE_URL` | `postgresql://fc_app:app@localhost:5432/forecast` | API, worker хоёуланд заавал |
| `ADMIN_PASSWORD` | өөрийн сонгосон нууц үг | Хэрэглэгч огт байхгүй үед `admin` хэрэглэгчийг энэ нууц үгээр үүсгэнэ |
| `JWT_SECRET` | урт санамсаргүй мөр | Туршилтаас өөр орчинд заавал сольно |
| `FILE_STORE` | `./filestore` (анхдагч) | Оруулсан файл хадгалах хавтас |
| `WORKER_PROCESSES` | анхдагч нь CPU − 1, дээд тал нь 4 | Worker хэдэн процесс асаахыг заана |

**Терминал 1, API** (`backend` хавтаснаас):

```bash
# Linux, macOS
export DATABASE_URL=postgresql://fc_app:app@localhost:5432/forecast
export ADMIN_PASSWORD=admin-pass-123
uvicorn fcsys.api.main:app --port 8000
```

```powershell
# Windows PowerShell
$env:DATABASE_URL="postgresql://fc_app:app@localhost:5432/forecast"
$env:ADMIN_PASSWORD="admin-pass-123"
uvicorn fcsys.api.main:app --port 8000
```

API-ийн баримт бичиг `http://localhost:8000/docs` хаягаар нээгдэнэ.

**Терминал 2, worker** (`backend` хавтаснаас, ижил `DATABASE_URL`-тай):

```bash
python -m fcsys.engine.worker
```

**Терминал 3, вэб** (`frontend` хавтаснаас):

```bash
npm install          # анх удаа
npm run dev
```

Хөтчөөр `http://localhost:5173` нээж, `admin` / `ADMIN_PASSWORD`-оор нэвтэрнэ. Вэб `/api` хүсэлтийг
`http://localhost:8000` руу дамжуулдаг. API өөр порт дээр бол `API_URL=http://localhost:8010 npm run dev`
(PowerShell: `$env:API_URL="http://localhost:8010"; npm run dev`).

Менежер, удирдлагын хэрэглэгчийг админ «Хэрэглэгч ба эрх» хуудаснаас нэмнэ.

## 5. Демо өгөгдөл (заавал биш)

API болон worker асаалттай үед төслийн үндсэн хавтаснаас (backend-ийн virtualenv идэвхтэй байна):

```bash
python scripts/gen_synthetic.py --out data/synthetic --seed 42
python scripts/demo_seed.py --api http://localhost:8000/api/v1 --admin-password admin-pass-123 --data data/synthetic
```

Эхний тушаал 4 жилийн, 91 цуваатай синтетик борлуулалт үүсгэнэ. Хоёр дахь нь түүнийг API-аар оруулж, чанарын
асуудлыг шийдээд таамаглал гаргана (хэдэн минут болно). Дууссаны дараа `manager` / `manager-demo-pass` (менежер),
`executive` / `executive-demo-pass` (удирдлага) хэрэглэгчээр нэвтэрч болно.

Өөрийн өгөгдлөөр ажиллах бол менежерээр нэвтэрч «Өгөгдөл оруулах» → «Өгөгдөл шалгах» → «Таамаглах» →
«Барааны таамаглал» алхмаар явна. Файлд огноо, бараа, салбар, тоо хэмжээний багана байх хэрэгтэй (CSV эсвэл Excel).

## 6. Тест

PostgreSQL 16-ийн superuser эрх хэрэгтэй (тест бүр түр сан үүсгэж устгадаг):

```bash
cd backend
TEST_PG_SUPER_URL=postgresql://postgres:<нууц үг>@localhost:5432/postgres python -m pytest -q
```

Эрэлтийн шалгалт (жинхэнэ эрэлт нь мэдэгдэх синтетик өгөгдөл): `scripts/gen_demand_test.py`, `scripts/check_demand_test.py`.