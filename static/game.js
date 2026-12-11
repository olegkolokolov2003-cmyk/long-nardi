function startGame() {
    const board = document.createElement("div");
    board.className = "game-screen";

    board.innerHTML = `
        <div class="game-header">
            <div>
                <div class="game-title">LONG NARDI</div>
                <small>КЛАССИЧЕСКАЯ ИГРА</small>
            </div>
            <div class="player-info">
                <div>ВАШ ХОД</div>
                <strong>Белые</strong>
            </div>
        </div>

        <div class="player-info">
            Чёрный игрок
        </div>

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

    document.body.innerHTML = "";
    document.body.appendChild(board);

    const topPoints = document.getElementById("top-points");
    const bottomPoints = document.getElementById("bottom-points");

    for (let i = 0; i < 12; i++) {
        const top = document.createElement("div");
        top.className = "point";
        top.dataset.point = i + 1;

        const bottom = document.createElement("div");
        bottom.className = "point bottom";
        bottom.dataset.point = 24 - i;

        topPoints.appendChild(top);
        bottomPoints.appendChild(bottom);
    }

    document.getElementById("roll-button").addEventListener("click", () => {
        const first = Math.floor(Math.random() * 6) + 1;
        const second = Math.floor(Math.random() * 6) + 1;

        document.getElementById("die1").textContent = first;
        document.getElementById("die2").textContent = second;

        document.getElementById("game-status").textContent =
            `Выпало: ${first} и ${second}`;
    });
}
