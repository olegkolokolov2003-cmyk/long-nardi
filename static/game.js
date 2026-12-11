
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
            Выберите шашку
        </div>

        <button class="secondary" onclick="location.reload()">
            ВЕРНУТЬСЯ В МЕНЮ
        </button>
    `;

    document.body.replaceChildren(board);

    const top = document.getElementById("top-points");
    const bottom = document.getElementById("bottom-points");

    const position = Array.from({ length: 24 }, () => ({
        white: 0,
        black: 0
    }));

    // Начальная расстановка длинных нард.
    position[11].white = 15;
    position[23].black = 15;

    let selectedPoint = null;
    let dice = [];

    function drawBoard() {
        top.innerHTML = "";
        bottom.innerHTML = "";

        for (let i = 0; i < 12; i++) {
            createPoint(top, 12 - i, true);
            createPoint(bottom, 13 + i, false);
        }
    }

    function createPoint(container, number, upper) {
        const point = document.createElement("div");
        point.className = upper ? "point" : "point bottom";

        const index = number - 1;
        const color = position[index].white > 0 ? "white" :
                      position[index].black > 0 ? "black" : null;

        if (color) {
            const count = position[index][color];

            const stack = document.createElement("div");
            stack.className = "checker-stack";

            for (let i = 0; i < Math.min(count, 5); i++) {
                const checker = document.createElement("div");
                checker.className = `checker ${color}`;
                checker.style.position = "relative";
                checker.style.marginTop = i === 0 ? "0" : "-12px";
                stack.appendChild(checker);
            }

            point.appendChild(stack);

            const label = document.createElement("span");
            label.textContent = count;
            label.className = "checker-count";
            point.appendChild(label);
        }

        const numberLabel = document.createElement("small");
        numberLabel.textContent = number;
        numberLabel.className = "point-number";
        point.appendChild(numberLabel);

        point.addEventListener("click", () => {
            if (position[index].white > 0) {
                selectedPoint = index;
                document.getElementById("game-status").textContent =
                    `Выбрана белая шашка на пункте ${number}`;
                drawBoard();
                return;
            }

            if (selectedPoint !== null && dice.length > 0) {
                document.getElementById("game-status").textContent =
                    "Проверка ходов будет подключена следующим этапом.";
            }
        });

        container.appendChild(point);
    }

    document.getElementById("roll-button").addEventListener("click", () => {
        const a = Math.floor(Math.random() * 6) + 1;
        const b = Math.floor(Math.random() * 6) + 1;

        dice = a === b ? [a, a, a, a] : [a, b];

        document.getElementById("die1").textContent = a;
        document.getElementById("die2").textContent = b;

        document.getElementById("game-status").textContent =
            `Выпало: ${a} и ${b}. Выберите шашку.`;
    });

    drawBoard();
}
