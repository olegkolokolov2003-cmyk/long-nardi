function startGame() {
    const board = document.createElement("div");
    board.className = "game-screen";

    board.innerHTML = `
        <div class="game-header">
            <div>
                <div class="game-title">LONG NARDI</div>
                <small>CLASSIC BACKGAMMON</small>
            </div>
            <div class="player-info">
                ВАШ ХОД<br><strong>Белые</strong>
            </div>
        </div>

        <div class="player-info">Чёрные — соперник</div>

        <div class="board">
            <div class="board-inner" id="top-points"></div>
            <div class="board-center"></div>
            <div class="board-inner" id="bottom-points"></div>
        </div>

        <div class="dice-area">
            <div class="die" id="die1">⚄</div>
            <div class="die" id="die2">⚂</div>
        </div>

        <button id="roll-button">БРОСИТЬ КУБИКИ</button>

        <div class="status" id="game-status">
            Ожидание начала игры
        </div>

        <button class="secondary" onclick="location.reload()">
            ВЕРНУТЬСЯ В МЕНЮ
        </button>
    `;

    document.body.replaceChildren(board);

    const top = document.getElementById("top-points");
    const bottom = document.getElementById("bottom-points");

    for (let i = 0; i < 12; i++) {
        const upper = document.createElement("div");
        upper.className = "point";
        upper.dataset.point = i + 1;

        const lower = document.createElement("div");
        lower.className = "point bottom";
        lower.dataset.point = 24 - i;

        top.appendChild(upper);
        bottom.appendChild(lower);
    }

    // Начальная расстановка: 15 шашек каждого игрока.
    // Пока это визуальная расстановка, не игровая логика.
    function addStack(point, color) {
        for (let i = 0; i < 15; i++) {
            const checker = document.createElement("div");
            checker.className = `checker ${color}`;
            checker.style.position = "absolute";
            checker.style.top = `${8 + i * 7}px`;
            checker.style.left = "50%";
            checker.style.transform = "translateX(-50%)";
            point.appendChild(checker);
        }

        const count = document.createElement("span");
        count.textContent = "15";
        count.style.cssText = `
            position:absolute;
            z-index:5;
            top:110px;
            left:50%;
            transform:translateX(-50%);
            color:#e7bd78;
            font-weight:bold;
        `;
        point.appendChild(count);
    }

    addStack(top.children[0], "white");
    addStack(bottom.children[11], "black");

    document.getElementById("roll-button").addEventListener("click", () => {
        const a = Math.floor(Math.random() * 6) + 1;
        const b = Math.floor(Math.random() * 6) + 1;

        document.getElementById("die1").textContent = a;
        document.getElementById("die2").textContent = b;

        document.getElementById("game-status").textContent =
            `Выпало: ${a} и ${b}`;
    });
}
