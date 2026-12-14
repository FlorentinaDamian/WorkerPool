# WorkerPool

Sistem distribuit în Python format dintr-un **master** și mai mulți **workeri**. Masterul ia cele mai populare site-uri pe țară de pe [Semrush](https://www.semrush.com/website/top/) și le pune într-o coadă Redis. Workerii preiau task-urile în paralel, descarcă paginile și le salvează pe disc.

## Cum funcționează

```
Semrush (top site-uri pe țară)
        |
     MASTER   -> extrage linkurile și creează task-uri
        |
  COADA (Redis)
   |      |      |
Worker  Worker  Worker  -> descarcă paginile
   |      |      |
   downloads/<țară>/<site>.html
```

Fiecare task este un mesaj JSON:

```json
{"link": "https://example.com", "disk_path": "downloads/ro/example.html"}
```

- `link`: pagina de descărcat (trebuie să înceapă cu `http`)
- `disk_path`: locul unde se salvează

## Stadiu

| Fază | Conținut | Stadiu |
|---|---|---|
| 1 | Coadă, CLI, structură, logging | gata |
| 2 | Master: linkuri Semrush, top 20 pe țară | gata |
| 3 | Master: trimiterea task-urilor, cu retry | gata |
| 4 | Workeri: descărcare și salvare | gata |
| 5 | Paralelism și recuperare din erori | gata |
| 6 | Loguri, statistici, finisare | gata |

## Cerințe

- Python 3.10 sau mai nou
- Docker (pentru Redis)
- Git

## Instalare

```bash
git clone https://github.com/FlorentinaDamian/WorkerPool.git
cd WorkerPool
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Pornește Redis:

```bash
docker run -d --name redis -p 6379:6379 redis
docker exec -it redis redis-cli ping    # răspuns: PONG
```

Data viitoare, dacă containerul există dar e oprit: `docker start redis`.

## Configurare

Setările sunt în `config.json`:

| Cheie | Descriere | Exemplu |
|---|---|---|
| `redis_host` | adresa serverului Redis | `localhost` |
| `redis_port` | portul (1-65535) | `6379` |
| `redis_db` | baza de date Redis | `0` |
| `queue_name` | numele cozii, nevid | `workerpool:tasks` |
| `download_dir` | folderul pentru pagini | `downloads` |
| `log_dir` | folderul pentru loguri | `logs` |

La pornire, configurația este validată (chei lipsă, port invalid, nume de coadă gol), iar erorile apar ca `ValueError` cu mesaj clar.

## Utilizare

```bash
python main.py gather      # arată task-urile pregătite (fără să le publice)
python main.py publish     # master: adună linkurile și le pune în coadă
python main.py worker      # worker: descarcă până se golește coada
python main.py --help
```

Pentru paralelism, pornește mai mulți workeri în terminale separate (`python main.py worker`).

| Comandă | Ce face |
|---|---|
| `enqueue <link> <disk_path>` | adaugă un task în coadă |
| `dequeue` | scoate cel mai vechi task (FIFO) |
| `size` | numărul de task-uri în așteptare |
| `gather` | master: extrage linkurile de pe Semrush și afișează task-urile |
| `publish` | master: `gather` + trimiterea în coadă, cu retry |
| `worker` | pornește un worker |
| `recover` | pune înapoi în coadă task-urile rămase în `processing` (doar când nu rulează niciun worker) |
| `status` | `pending`, `processing`, `failed` |
| `stats` | status, contoare (`ok`, `failed`, `bytes`) și fișiere de pe disc |
| `failed` | lista task-urilor eșuate, cu motivul |
| `clear` | șterge coada, listele și contoarele |

Dacă Redis nu rulează, programul loghează o eroare clară, fără traceback.

## Structura proiectului

```
WorkerPool/
├── main.py               # CLI (argparse)
├── config.json           # setările
├── workerpool/
│   ├── config.py         # citire și validare configurație
│   ├── message.py        # clasa Task (format JSON)
│   ├── task_queue.py     # coada fiabilă peste Redis (reserve/ack/fail)
│   ├── master.py         # extragere linkuri Semrush, creare și trimitere task-uri
│   ├── worker.py         # descărcare, retry, contoare
│   └── logger.py         # logging pe ecran și JSON în fișier
├── requirements.txt
├── downloads/            # paginile descărcate
└── logs/                 # workerpool.log
```

## Detalii de proiectare

- **Coada fiabilă:** `reserve` mută atomic (`BLMOVE`) un task din `workerpool:tasks` în `workerpool:tasks:processing`. După descărcare, `ack` îl șterge, iar la eroare permanentă `fail` îl mută în `workerpool:tasks:failed`. Dacă un worker cade, task-ul rămâne în `processing` și `recover` îl readuce în coadă. Astfel un task nu se pierde.
- **Mai mulți workeri:** `BLMOVE` este atomic, deci doi workeri nu primesc același task.
- **Master:** paginile Semrush conțin lista de site-uri în JSON-LD (`ItemList`). Domeniile pentru adulți sunt filtrate înainte de a crea task-uri. Trimiterea în coadă se reia de până la 3 ori cu pauză crescătoare dacă Redis dă eroare.
- **Erori în worker:** timeout, eroare de conexiune și HTTP 429/500/502/503/504 sunt *tranzitorii* (retry cu pauze de 1 s și 2 s). Restul (403, 404, răspuns gol, eroare la salvare) sunt *permanente*. Blocajele (403) nu se ocolesc.
- **Mesaje:** JSON validat la citire (obiect, ambele câmpuri, link `http`). Un mesaj invalid ajunge în lista `failed`.
- **Loguri:** pe ecran cu componenta (`master`, `worker-<pid>`, `cli`) și în `logs/workerpool.log` ca JSON, câte o linie pe eveniment.
- **Statistici:** contoare în Redis (`workerpool:tasks:stats`); la un test complet `ok + failed` trebuie să fie egal cu numărul de task-uri, iar `ok` cu numărul de fișiere de pe disc.

## Stil de cod

Cod conform PEP 8 și PEP 257 (docstring pentru fiecare modul, clasă, funcție și metodă):

```bash
pip install flake8 pydocstyle
flake8 --max-line-length=79 --exclude=venv .
pydocstyle --convention=pep257 main.py workerpool
```

## Teste manuale

```bash
python main.py enqueue https://example.com downloads/a.html   # Enqueued ...
python main.py size                                           # 1
python main.py dequeue                                        # Dequeued ...
python main.py dequeue                                        # Queue is empty
```

Test cu Redis oprit: `docker stop redis`, apoi `python main.py size` trebuie să afișeze o singură linie `ERROR`. Repornește cu `docker start redis`.

Test complet:

```bash
python main.py clear && rm -rf downloads/*
python main.py publish
python main.py worker        # în 3 terminale
python main.py stats
```