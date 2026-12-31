# League of Chess Patch 1.1

## Play it live

🎮 **[league-of-chess.com](https://league-of-chess.com)**

## Introduction
An online revision of the classic game of Chess. The idea came from a [thread](https://www.reddit.com/r/leagueoflegends/comments/3yf3d3/chess_patch_11_notes_by_riot_games/) posted to Reddit that parodied the balance of a video game. However, the rules were so intriguing that I was interested in bringing it to life.

**THIS IS STILL A WORK IN PROGRESS**

The roadmap is included in its own section below.

## Quickstart

### Docker Compose (Recommended)

The easiest way to run the full stack. No need to install Python, Node.js, or MongoDB, just Docker.

#### Prerequisites
- [Docker Desktop](https://docker.com) installed and running

#### Instructions

```bash
git clone <repo-url>
cd league-of-chess
cp .env.example .env        # then set MONGO_ROOT_PASSWORD in .env
./scripts/deploy.sh
```

Open http://localhost in your browser. The API is available at http://localhost/api/.

The script builds the images, runs the backend tests, and starts the stack only if they pass.

To stop:
```bash
docker compose down        # keeps database data
docker compose down -v     # removes database data too
```

This is the same stack that runs in production. See [docs/deployment.md](docs/deployment.md) for deploying it to a server, automatic deploys, backups, and adding a domain.

---

### Local Development (without Docker)

#### Prerequisites
- Python 3.12 with a virtual environment
- Node.js / npm
- A running MongoDB instance (easiest: `docker compose -f docker-compose.dev.yml up -d mongo` from the project root)

#### Setup (first time only)
```bash
python3 -m venv env
source env/bin/activate
pip install -r backend/requirements.txt
cd frontend && npm install
```

Create `frontend/.env.local` to point the frontend at the local backend:
```
REACT_APP_LOCAL=true
```

Configure the database connection by copying `.env.example` to `.env`:
```bash
cp .env.example .env
```

The default `MONGODB_URI=mongodb://localhost:27017/game_db` works if you started MongoDB via `docker compose -f docker-compose.dev.yml up -d mongo`.

#### Running

Start the backend (port 8080):
```bash
cd backend && python server.py
```

Start the frontend (port 3000) in a separate terminal:
```bash
cd frontend && npm start
```

Open http://localhost:3000 in your browser.

### Rule Asset Capture

Rule screenshots and GIFs can be regenerated from deterministic capture scenes instead of manual screenshots:

```bash
cd frontend && npm run capture:rules
```

See [docs/rule-asset-capture.md](docs/rule-asset-capture.md) for scene previews, crop-region behavior, and output options.

### Replay GIF Capture

Replay GIFs render actual game board states from the replay endpoint in headless Chrome, producing pixel-accurate animated GIFs for visual review. Requires the backend running on `localhost:8080`:

```bash
cd frontend && npm run capture:replay -- --game-id <id>
cd frontend && npm run capture:replay -- --game-id <id> --skip-build --output /tmp/replay.gif
```

Generated GIFs are saved to `replays/` by default. Use these to quickly verify replay correctness after changes to game mechanics or the replay system.

### Tests

To run the tests, navigate to the project root and run the following in your terminal. The integration tests need a running MongoDB instance (see Local Development above).

```bash
python3 -m venv env
source env/bin/activate
pip install -r backend/requirements.txt
PYTHONPATH="$PWD/backend" pytest -n auto
```

Use `PYTHONPATH="$PWD/backend" pytest -o log_cli=true --log-cli-level=DEBUG` if you need to debug (note: `-n auto` is incompatible with `-s` and log output flags, so drop it when debugging).

## Deployment

League of Chess is self-hosted on a single VPS with Docker Compose.

| Piece | What it does |
|---|---|
| **DigitalOcean Droplet** (Ubuntu 24.04) | Runs the whole stack |
| **Docker Compose** | Orchestrates the frontend, backend, and database containers |
| **Caddy** | Serves the React build, proxies `/api/*` to the backend, and handles HTTPS automatically via Let's Encrypt |
| **Backend** (Python / Uvicorn) | Game API on an internal port, not exposed publicly |
| **MongoDB 7** | Database, reachable only on the internal Docker network |
| **Cloudflare** | Domain registrar and DNS for `league-of-chess.com` |
| **GitHub Container Registry** | Hosts the prebuilt frontend/Caddy and backend images |

### Architecture

```
Browser ──HTTPS──▶ Caddy ──┬──▶ React static build
                           └──▶ /api/* ──▶ Backend ──▶ MongoDB
```

See [docs/deployment.md](docs/deployment.md) for how to deploy, back up, and operate it.

## Patch Notes
There are quite a few changes here that will dramatically alter gameplay, especially large buffs to Bishops and Queens as well as some nerfs for Knights and Rooks.

### Chessman Updates

#### Pawns
To speed up games, the behavior of pawns was altered. Pawns often determine the structure of a game.

* If your average piece value is at least 2 points higher than your opponent's, your pawns become more effective against enemy pawns. Their capture range extends to directly in front of them as opposed to diagonals, but only when capturing other pawns.
* If your average piece value is at least 3 points higher than your opponent's, your pawns become more effective defending against enemy pawns. They can no longer be captured by enemy pawns.

#### Knights
The ponies of the board were a bit strong, especially in the early game. This change brings them more in line with other units by removing their ability to ignore unit collision and will allow other pieces more counterplay against Knights.

* Knights can no longer jump over other units.

#### Bishops
As long-range marksmen, Bishops excel at dealing damage from long ranges, but are easily flanked and picked off by other units. This change will more clearly define these strengths at a distance and weaknesses in close combat.

* Bishops' movement and capture actions Energize them, building up to 100 stacks. Upon reaching full stacks, the Bishop's next capture action can capture other pieces by landing on any square diagonally adjacent to the opponent's piece.
* Bishops can now be captured by landing on any square adjacent to them, even those not on diagonals.
* Additionally, if a Bishop is threatening to capture a piece, at the end of the Bishop's turn the opposing piece gets a stack of a debuff. On the third hit of the debuff, the Bishop may immediately capture the enemy piece.

#### Rooks
Rooks have long abused their ability to control an entire file, or row of squares, and dominate the flow of the board. All pieces' control over files is being toned down, but it was decided to nerf the powers of Rooks regardless just for good measure. The mid-game power of Rooks was too high for a piece meant to shine in the late game. The changes below reflect both of these, and will separate the good Rooks from the great ones.

* Rooks' movement and capture range now scales with game length. It begins at 3 and gains 1 maximum movement and capture range every 5 turns after the 10th turn of the game.

#### Queens
Queens have long been a strong piece, and because of the dynamic gameplay they offer, they're being buffed.

* If a Queen moves but does not capture an enemy piece, it stuns all enemy pieces adjacent to it for 1 turn.
* Additionally, Queens now reset on kills and assists. If a Queen captures a piece and is not in danger of being captured herself afterward, she gains the ability to move or capture again. Assists are defined as being able to capture a piece, but allowing another unit to last hit it instead.
* A stunned Queen cannot move, so she does not get a reset from an assist while she is stunned.

#### Kings
We felt Kings were not making a big enough impact and were boring and uninteresting to play, so we are adding minigames to them.

* Every 10 turns, a Sword in the Stone appears on a random location on the map. The King can pick up the sword and prove himself as the rightful ruler of the throne. Upon picking up the sword, he gets the Divine Right buff, which absorbs 1 instance of check or checkmate: the buff is used up and the player gets one free turn to make any move, even one that leaves the King attacked. If the King is still attacked after the opponent's next move, check or checkmate applies as normal. A King holding the buff can also spend it himself by stepping onto an attacked square (for example to capture a defended piece); that covers the step only, so he is in check as normal once the opponent has moved.
* Additionally, Kings now benefit from their teammates killing enemy units. For every enemy unit that is captured that is not captured by the King, the King gets +1 gold. The King can use his gold to purchase additional units upon visiting his base (starting square), with an exchange rate of 2 gold per 1 point value of the piece being bought. However, Queens cannot be bought in this way.

### General Gameplay Updates

#### File Control
As mentioned previously with the Rook nerfs, pieces' abilities to monopolize control over a file are being toned down. Hopefully this will make for more interesting games.

* Pieces moving down a file cannot move past the center unless they are already on the center. The center is defined as the 4x4 square in the center of the board, enclosed between c3, c6, f3, and f6.

#### White Side Advantage
For millennia White side players have had the advantage in win rate over their Black side counterparts. To maintain game balance, slight adjustments are being made to give Black players a better competitive chance.

* Black players now start the game with a pawn on d6 instead of d7.

#### Neutral Objectives
As part of an attempt to quicken the pace of games, a few neutral objectives are being added to the board so that players are more inclined to break mid-game gridlocks.

These objectives take the form of neutral pieces that can be captured. This occurs by bringing the neutral piece's hit points to 0. Moving a unit adjacent to or on top of the neutral piece removes 1 hit point. However, pieces that spend more than 1 turn adjacent to or on top of a neutral piece are immediately destroyed.

If a neutral monster goes 3 turns without losing health, it is instantly healed to full health.

Buffs granted by capturing neutral pieces are given to the player who reduces the piece's health to 0.

*Dragon: 5 hp*

Every 10 turns, the Dragon spawns on the h4 square. Capturing the Dragon grants a stacking buff.

- 1 stack - Pawns gain +1 movement
- 2 stacks - All pieces deal +1 bonus damage to neutral pieces
- 3 stacks - Pieces ignore unit collision with ally pawns
- 4 stacks - Pieces ignore unit collision with ally units
- 5 stacks - Pieces can capture enemy units by occupying an adjacent square. Still, only 1 unit per turn can be captured, and in cases where multiple units can be captured in this way, the opponent chooses which to lose. This buff lasts 3 turns.

*Board Herald: 5 hp*

Spawns on the a5 square every 10 turns. Grants a 4-turn buff only to the piece that captured it. Pawns adjacent to the piece can capture other pawns and pieces 1 square in front of them.

*Baron Nashor: 10 hp*

Spawns on the a5 square every 15 turns after the 20th turn. Grants a 4-turn buff to all pawns. All ally pawns can capture other pawns and pieces 1 square in front of them. Additionally, they cannot be captured by other pawns. If enemy pawns are currently immune to your pawns, the Baron buff negates this for the duration of the buff.

## Credits

* Original concept by /u/Zaaptastic on /r/leagueoflegends
* Piece assets by Dani Maccari - https://dani-maccari.itch.io/
* Dragon asset by kukuchangmin - https://www.deviantart.com/kukuchangmin
* Board Herald asset by u/Hamzilla15 on /r/leagueoflegends - https://www.reddit.com/r/leagueoflegends/comments/6qvj71/did_some_pixel_art_of_baron_nashor_for_the_pixel/
* Baron Nashor asset by ThumbsDown - https://thumbz-down.tumblr.com/post/122327767691/baron-nashor-from-league-of-legends-i-did-a-while
* Title Font by Yuji Oshimoto - http://www.o4.jp.org
* Victory/Defeat Text by /u/gmedley - https://www.reddit.com/r/PixelArt/comments/4qm2rf/oc_3d_victorydefeat_text/

## Roadmap

### Frontend
* board ✅
* rudimentary GameStateContext to be built further upon ✅
* white and black players ✅
* neutral monsters ✅
* captured pieces ✅
* piece status effects ✅
* health points for neutral monsters ✅
* sword in stone buff ✅
* rules on click ✅
* pixel font ✅
* ensure that pieces + monsters can be on same square ✅
* win + loss screens ✅
* checkmate protection status effect ✅
* shop (with light/normal green square for shop square) ✅
* Add a "Surrender Piece" button to choose which piece to give up after being marked for death amid five dragon buff stacks for the enemy (remember to add piece to captured pieces array) ✅
* Allow user to restart game from HUD (small button in corner) ✅
* rename game to League of Chess ✅
* for consistency add recursion to convertKeysToSnakeCase() and convertKeysToCamelCase() ✅
* provide UI to indicate neutral monster buffs (color tint or small monster icons next to pieces + number for stacked buffs) + (board herald buff spreading to pawn must be handled on frontend) ✅
* change favicon and website/tab title ✅
* add castle button ✅
* make victory and defeat UI transparent ✅
* add UI for draw ✅
* shop rework ✅
* pawn exchange ✅
* visual cue for a player being able to go again ✅
* visual cue for turn being skipped (this might be optional since pieces themselves are stunned and user should be able to parse that all their pieces are stunned and king can't move while CPU goes) ✅
* redo assets for rules ✅
* make extra-turn reason indicator more obvious (e.g. queen assist/kill)

### Backend
* MongoDB database ✅
* FastAPI ✅
    - POST game (creates gameState object, along with other game oriented information as seen in GameStateContext.js) ✅
    - GET game ✅
    - PUT game (only an API endpoint that allows for updates to gamestate object) ✅
* hook up endpoints to backend (at this stage enemy pieces incapable of moving) ✅
* expand PUT game with game logic, MUST BE DEVELOPED WITH pytest unit tests ✅
    - getPossibleMoves() (ignore buff logic for now)
        - getPossibleMovesForPawn() ✅
        - getPossibleMovesForKnight() ✅
        - getPossibleMovesForBishop() ✅
        - getPossibleMovesForRook() ✅
        - getPossibleMovesForQueen() ✅
        - getPossibleMovesForKing() ✅
    - add check and checkmate logic ✅
    - handle possibility that a piece can move to a square containing a neutral monster and another piece (where it captures the other piece and damages the neutral monster) ✅
    - neutral monster buff implementation ✅
    - split moves.py into per-piece modules ✅
    - add type annotations, module/function docstrings, and TypedDicts (especially GameState) to improve code maintainability ✅
    - finalize shop and pawn exchange logic (and UI) ✅
    - expand getPossibleMoves() to be able to dynamically take into consideration neutral monster buffs (while finalizing UI) ✅
    - clean up PUT game endpoint for easier readability and maintainability ✅
* Finishing touches on frontend
* AI - https://www.chessprogramming.org/Evaluation#Publications (see [docs/cpu-eval-research.md](docs/cpu-eval-research.md) for compiled research)
    - rudimentary EASY enemy AI (chooses random moves from possible moves) ✅
    - enemy AI algorithm: evaluation function + lookahead search, at most 2 seconds per move, prioritizes neutral monsters ✅
    - ADVANCED (HARD) enemy AI: each turn, 25% random move and 75% the algorithm ✅
    - MEDIUM enemy AI: each turn, 50% random move and 50% the algorithm ✅
* Log moves to a `game_moves` collection for full game history and bug report tracing ✅
* provide mechanism for user bug reports (frontend sends game id and user feedback to backend and backend records info) ✅

### Production-Ready Development
* Restructure project for deployment ✅
* Dockerize project with Docker Compose ✅
* Add database setup to instructions in README ✅
* Un-nest the code (extraction and inversion) - https://www.youtube.com/watch?v=CFRhGnuXG-4&t=40s ✅
* Clean up and refactor code ✅
* Linting (Black for Python backend) ✅
* Proofread and finalize README ✅
* Deploy ✅

### Known Bugs (to be addressed later)
* "auto dark mode for web contents" experimental Chrome feature (chrome://flags) messes up the color scheme
