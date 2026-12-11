
function startGame() {
    const screen = document.createElement("main");
    screen.className = "game-screen";

    screen.innerHTML = `
        <header class="game-header">
            <div>
                <div class="game-title">LONG NARDI</div>
                <small>CLASSIC BACKGAMMON</small>
            </div>
            <div class="player-info">
                ВАШ ХОД<br><strong>Белые</strong>
            </div>
        </header>

        <div class="player-info" style="margin-bottom:12px">
            СОПЕРНИК · ЧЁРНЫЕ
        </div>

        <section class="board">
            <div class="board-inner" id="top-points"></div>
            <div class="board-center"></div>
            <div class="board-inner" id="bottom-points"></div>
        </section>

        <div class="dice-area">
            <div class="die" id="die1"></div>
            <div class="die" id="die2"></div>
        </div>

        <button id="roll-button">БРОСИТЬ КУБИКИ</button>
        <div class="status" id="game-status">Бросьте кубики</div>

        <button class="secondary" onclick="location.reload()">
            ВЕРНУТЬСЯ В МЕНЮ
        </button>
    `;

    document.body.replaceChildren(screen);

    const top = document.getElementById("top-points");
    const bottom = document.getElementById("bottom-points");

    const board = Array.from({ length: 24 }, () => ({
        white: 0,
        black: 0
    }));

    // Визуальная начальная расстановка.
    board[11].white = 15;
    board[23].black = 15;

    let dice = [];

    function createDie(value) {
        const patterns = {
            1: [5],
            2: [1, 9],
            3: [1, 5, 9],
            4: [1, 3, 7, 9],
            5: [1, 3, 5, 7, 9],
            6: [1, 3, 4, 6, 7, 9]
        };

        return `
            <div style="
                width:100%;
                height:100%;
                padding:9px;
                display:grid;
                grid-template-columns:repeat(3,1fr);
                grid-template-rows:repeat(3,1fr);
                gap:3px;
            ">
                ${Array.from({length:9}, (_,i) => `
                    <span style="
                        display:grid;
                        place-items:center;
                        grid-column:${i % 3 + 1};
                        grid-row:${Math.floor(i / 3) + 1};
                    ">
                        ${patterns[value].includes(i + 1)
                            ? '<span style="width:9px;height:9px;border-radius:50%;background:#302015;box-shadow:inset 0 1px 2px #0008"></span>'
                            : ''}
                    </span>
                `).join("")}
            </div>
        `;
    }

    function drawPoint(container, number, isBottom) {
        const index = number - 1;
        const point = document.createElement("div");

        point.className = "point" + (isBottom ? " bottom" : "");
        point.dataset.point = number;

        const color = board[index].white > 0 ? "white" :
                      board[index].black > 0 ? "black" : null;

        if (color) {
            const count = board[index][color];
            const stack = document.createElement("div");

            stack.className = "checker-stack";

            for (let i = 0; i < Math.min(count, 5); i++) {
                const checker = document.createElement("div");
                checker.className = `checker ${color}`;
                stack.appendChild(checker);
            }

            point.appendChild(stack);

            if (count > 5) {
                const label = document.createElement("span");
                label.className = "checker-count";
                label.textContent = count;
                point.appendChild(label);
            }
        }

        const label = document.createElement("span");
        label.className = "point-number";
        label.textContent = number;
        point.appendChild(label);

        container.appendChild(point);
    }

    function drawBoard() {
        top.innerHTML = "";
        bottom.innerHTML = "";

        // Верхний ряд: пункты 13–24.
        for (let n = 13; n <= 24; n++) {
            drawPoint(top, n, false);
        }

        // Нижний ряд: пункты 12–1.
        for (let n = 12; n >= 1; n--) {
            drawPoint(bottom, n, true);
        }
    }

    document.getElementById("roll-button").addEventListener("click", () => {
        const first = Math.floor(Math.random() * 6) + 1;
        const second = Math.floor(Math.random() * 6) + 1;

        dice = first === second
            ? [first, first, first, first]
            : [first, second];

        const die1 = document.getElementById("die1");
        const die2 = document.getElementById("die2");

        die1.innerHTML = createDie(first);
        die2.innerHTML = createDie(second);

        die1.classList.remove("rolling");
        die2.classList.remove("rolling");

        void die1.offsetWidth;

        die1.classList.add("rolling");
        die2.classList.add("rolling");

        document.getElementById("game-status").textContent =
            `Выпало ${first} и ${second}`;
    });

    drawBoard();
}



