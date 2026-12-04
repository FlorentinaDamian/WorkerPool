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
| 2 | Master: linkuri Semrush, top 20 pe țară | de făcut |
| 3 | Master: trimiterea task-urilor, cu retry | de făcut |
| 4 | Workeri: descărcare și salvare | de făcut |
| 5 | Paralelism și recuperare din erori | de făcut |
| 6 | Loguri, statistici, finisare | de făcut |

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
pip install redis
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

## Utilizare (Phase 1)

```bash
python main.py enqueue https://example.com downloads/ro/example.html
python main.py size
python main.py dequeue
python main.py --help
```

| Comandă | Ce face |
|---|---|
| `enqueue <link> <disk_path>` | adaugă un task în coadă |
| `dequeue` | scoate cel mai vechi task (FIFO) |
| `size` | afișează câte task-uri așteaptă |

Dacă Redis nu rulează, programul loghează o eroare clară, fără traceback.

## Structura proiectului

```
WorkerPool/
├── main.py               # CLI (argparse)
├── config.json           # setările
├── workerpool/
│   ├── config.py         # citire și validare configurație
│   ├── message.py        # clasa Task (format JSON)
│   ├── task_queue.py     # enqueue / dequeue / size peste Redis
│   └── logger.py         # logging pe ecran și în fișier
├── downloads/            # paginile descărcate
└── logs/                 # workerpool.log
```

## Detalii de proiectare

- **Coada** este o listă Redis: `LPUSH` adaugă, `RPOP` scoate, `LLEN` numără. Ordinea este FIFO.
- **Mesajele** sunt serializate JSON; la citire sunt validate (obiect JSON, ambele câmpuri, link `http`).
- **Logurile** merg pe ecran și în `logs/workerpool.log`.
- **Limitare cunoscută:** un task scos cu `RPOP` se pierde dacă workerul cade înainte să termine. Se tratează în Phase 5.

## Teste manuale

```bash
python main.py enqueue https://example.com downloads/a.html   # Enqueued ...
python main.py size                                           # 1
python main.py dequeue                                        # Dequeued ...
python main.py dequeue                                        # Queue is empty
```

Test cu Redis oprit: `docker stop redis`, apoi `python main.py size` trebuie să afișeze o singură linie `ERROR`. Repornește cu `docker start redis`.