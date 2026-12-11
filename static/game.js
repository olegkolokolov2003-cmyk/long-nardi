
function startGame() {
    if (typeof Phaser === "undefined") {
        alert("Phaser не загрузился. Обнови страницу.");
        return;
    }

    // Не допускаем повторного запуска игры.
    if (window.nardiGame) {
        window.nardiGame.destroy(true);
        window.nardiGame = null;
    }

    const oldStyle = document.getElementById("nardi-phaser-style");
    if (oldStyle) oldStyle.remove();

    const style = document.createElement("style");
    style.id = "nardi-phaser-style";

    style.textContent = `
        * {
            box-sizing: border-box;
        }

        html, body {
            margin: 0;
            width: 100%;
            min-height: 100%;
            background: #100b08;
        }

        body {
            color: #f1dfbd;
            font-family: Georgia, serif;
        }

        .nardi-app {
            width: 100%;
            height: 100dvh;
            min-height: 560px;
            padding: 8px 16px;
            display: flex;
            flex-direction: column;
            overflow: hidden;
            background:
                radial-gradient(ellipse at 50% 35%, #392318, #120c08 75%);
        }

        .nardi-header {
            width: 100%;
            max-width: 1500px;
            min-height: 48px;
            margin: 0 auto 6px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
        }

        .nardi-brand {
            font-size: clamp(20px, 2.5vw, 30px);
            font-weight: bold;
            letter-spacing: 4px;
            color: #e8c184;
            text-shadow: 0 2px 12px #000;
        }

        .nardi-sub {
            font-size: 9px;
            letter-spacing: 3px;
            color: #a88a61;
            margin-top: 3px;
        }

        .nardi-turn {
            padding: 7px 17px;
            border: 1px solid #876039;
            border-radius: 7px;
            background: linear-gradient(145deg,#302016,#130e0a);
            text-align: center;
            font-size: 10px;
        }

        .nardi-turn strong {
            display: block;
            margin-top: 2px;
            font-size: 15px;
            color: #f4d7a5;
        }

        .nardi-opponent {
            width: 100%;
            max-width: 1500px;
            margin: 0 auto 6px;
            padding: 6px 12px;
            border: 1px solid #67472e;
            border-radius: 5px;
            background: #1b120d;
            color: #c6a77d;
            font-size: 10px;
            letter-spacing: 2px;
        }

        .nardi-layout {
            width: 100%;
            flex: 1;
            min-height: 0;
            display: flex;
            justify-content: center;
            align-items: center;
        }

        #nardi-stage {
            width: min(100%, calc((100dvh - 165px) * 1.777));
            aspect-ratio: 1672 / 941;
            overflow: hidden;
            border: 4px solid #704329;
            border-radius: 10px;
            background: #142c23;
            box-shadow:
                0 18px 45px #000c,
                0 0 0 2px #c28b51,
                inset 0 0 20px #000;
        }

        #nardi-stage canvas {
            display: block;
            width: 100% !important;
            height: 100% !important;
        }

        .nardi-controls {
            width: 100%;
            max-width: 1100px;
            min-height: 65px;
            margin: 7px auto 0;
            padding: 6px 12px;
            display: flex;
            justify-content: center;
            align-items: center;
            gap: 15px;
            flex-shrink: 0;
            border: 1px solid #67472e;
            border-radius: 8px;
            background: linear-gradient(145deg,#26180f,#120d09);
        }

        .nardi-dice {
            display: flex;
            align-items: center;
            gap: 7px;
        }

        .nardi-die {
            width: 43px;
            height: 43px;
            padding: 5px;
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            grid-template-rows: repeat(3, 1fr);
            gap: 2px;
            border-radius: 8px;
            background: linear-gradient(145deg,#fffef7,#d1bd98);
            border: 2px solid #fff4dc;
            box-shadow: 0 3px 8px #0009, inset 0 0 5px #8e7654;
            transform: rotate(-5deg);
        }

        .nardi-die:nth-child(2) {
            transform: rotate(5deg);
        }

        .nardi-die span {
            display: block;
            width: 100%;
            height: 100%;
            border-radius: 50%;
            background: #382719;
            opacity: 0;
            box-shadow: inset 0 1px 2px #0008;
        }

        .nardi-die span.visible {
            opacity: 1;
        }

        .nardi-die.rolling {
            animation: diceRoll .55s ease;
        }

        @keyframes diceRoll {
            0% { transform: rotate(0deg) scale(.8); }
            35% { transform: rotate(180deg) scale(1.15); }
            70% { transform: rotate(300deg) scale(.9); }
            100% { transform: rotate(355deg) scale(1); }
        }

        .nardi-message {
            min-width: 130px;
        }

        .nardi-message strong {
            display: block;
            color: #f1d29b;
            font-size: 13px;
        }

        .nardi-message small {
            display: block;
            margin-top: 3px;
            color: #a18a6c;
            font-size: 10px;
        }

        .nardi-roll, .nardi-menu {
            padding: 10px 17px;
            border-radius: 6px;
            border: 1px solid #e0b36b;
            background: linear-gradient(145deg,#e2bb78,#8e592b);
            color: #29170b;
            font-weight: bold;
            font-size: 11px;
            letter-spacing: 1px;
            cursor: pointer;
            box-shadow: 0 3px 10px #0008;
            white-space: nowrap;
        }

        .nardi-roll:disabled {
            opacity: .55;
            cursor: default;
        }

        .nardi-menu {
            border-color: #73573a;
            background: #24180f;
            color: #d8bd94;
        }

        @media(max-width: 700px) {
            .nardi-app {
                height: auto;
                min-height: 100dvh;
                padding: 7px 5px;
                overflow: auto;
            }

            .nardi-header {
                min-height: 42px;
            }

            .nardi-brand {
                font-size: 20px;
                letter-spacing: 2px;
            }

            .nardi-sub {
                font-size: 8px;
                letter-spacing: 2px;
            }

            .nardi-turn {
                padding: 6px 10px;
            }

            .nardi-opponent {
                margin-bottom: 5px;
            }

            .nardi-layout {
                flex: none;
            }

            #nardi-stage {
                width: 100%;
                border-width: 3px;
                border-radius: 6px;
            }

            .nardi-controls {
                min-height: 58px;
                margin-top: 8px;
                padding: 7px 5px;
                gap: 8px;
                flex-wrap: wrap;
            }

            .nardi-die {
                width: 36px;
                height: 36px;
                padding: 4px;
            }

            .nardi-message {
                min-width: 95px;
            }

            .nardi-message strong {
                font-size: 11px;
            }

            .nardi-message small {
                font-size: 9px;
            }

            .nardi-roll, .nardi-menu {
                padding: 10px 11px;
                font-size: 10px;
            }
        }

        @media(max-width: 380px) {
            .nardi-controls {
                gap: 6px;
            }

            .nardi-menu {
                padding: 9px 8px;
            }
        }
    `;

    document.head.appendChild(style);

    const app = document.createElement("main");
    app.className = "nardi-app";

    app.innerHTML = `
        <header class="nardi-header">
            <div>
                <div class="nardi-brand">LONG NARDI</div>
                <div class="nardi-sub">CLASSIC BACKGAMMON</div>
            </div>

            <div class="nardi-turn">
                ВАШ ХОД
                <strong>Белые</strong>
            </div>
        </header>

        <div class="nardi-opponent">
            ● СОПЕРНИК · ЧЁРНЫЕ
        </div>

        <div class="nardi-layout">
            <div id="nardi-stage"></div>
        </div>

        <section class="nardi-controls">
            <div class="nardi-dice">
                <div class="nardi-die" id="die-one"></div>
                <div class="nardi-die" id="die-two"></div>
            </div>

            <div class="nardi-message">
                <strong id="nardi-status">Бросьте кубики</strong>
                <small id="nardi-hint">Ожидание вашего хода</small>
            </div>

            <button class="nardi-roll" id="nardi-roll">
                БРОСИТЬ КУБИКИ
            </button>

            <button class="nardi-menu" id="nardi-menu">
                В МЕНЮ
            </button>
        </section>
    `;

    document.body.replaceChildren(app);

    const BASE_W = 1200;
    const BASE_H = 675;

    let checkerObjects = [];
    let diceRolled = false;

    document.getElementById("nardi-menu").onclick = () => {
        location.reload();
    };

    // Создаём HTML-кубик с девятью позициями для точек.
    function createDieElement(element, value) {
        const patterns = {
            1: [4],
            2: [0, 8],
            3: [0, 4, 8],
            4: [0, 2, 6, 8],
            5: [0, 2, 4, 6, 8],
            6: [0, 2, 3, 5, 6, 8]
        };

        element.innerHTML = "";

        for (let i = 0; i < 9; i++) {
            const dot = document.createElement("span");

            if (patterns[value].includes(i)) {
                dot.classList.add("visible");
            }

            element.appendChild(dot);
        }
    }

    // Первоначально показываем пустые кубики.
    createDieElement(document.getElementById("die-one"), 1);
    createDieElement(document.getElementById("die-two"), 1);

    document.getElementById("die-one").style.opacity = ".35";
    document.getElementById("die-two").style.opacity = ".35";

    function rollDice() {
        if (diceRolled) return;

        const first = Phaser.Math.Between(1, 6);
        const second = Phaser.Math.Between(1, 6);

        const dieOne = document.getElementById("die-one");
        const dieTwo = document.getElementById("die-two");

        const button = document.getElementById("nardi-roll");

        button.disabled = true;

        [dieOne, dieTwo].forEach(die => {
            die.classList.remove("rolling");
            void die.offsetWidth;
            die.classList.add("rolling");
            die.style.opacity = "1";
        });

        createDieElement(dieOne, first);
        createDieElement(dieTwo, second);

        document.getElementById("nardi-status").textContent =
            `Выпало ${first} и ${second}`;

        document.getElementById("nardi-hint").textContent =
            first === second
                ? "Дубль — четыре одинаковых значения"
                : "Ваш бросок завершён";

        diceRolled = true;

        setTimeout(() => {
            button.disabled = false;
            button.textContent = "БРОСИТЬ СНОВА";
        }, 550);
    }

    document.getElementById("nardi-roll").onclick = rollDice;

    const config = {
        type: Phaser.CANVAS,
        parent: "nardi-stage",
        width: BASE_W,
        height: BASE_H,
        backgroundColor: "#10291f",

        scale: {
            mode: Phaser.Scale.FIT,
            autoCenter: Phaser.Scale.CENTER_BOTH
        },

        render: {
            antialias: true,
            pixelArt: false,
            roundPixels: false
        },

        scene: {
            preload,
            create
        }
    };

    function preload() {
        this.load.on("loaderror", file => {
            console.error("Ошибка загрузки:", file.src);

            document.getElementById("nardi-status").textContent =
                "Не удалось загрузить доску";

            document.getElementById("nardi-hint").textContent =
                "Проверь файл board.webp";
        });

        this.load.image("board", "/static/board.webp");
    }

    function create() {
        const scene = this;

        const board = scene.add.image(
            BASE_W / 2,
            BASE_H / 2,
            "board"
        );

        board.setDisplaySize(BASE_W, BASE_H);
        board.setDepth(0);

        drawNumbers(scene);
        createCheckerTextures(scene);

        createCheckerStack(scene, 12, "white", 15);
        createCheckerStack(scene, 24, "black", 15);

        const bar = scene.add.rectangle(
            600, 337, 5, 590, 0x000000, 0.16
        );

        bar.setDepth(1);

        scene.scale.on("resize", () => {
            scene.scale.refresh();
        });
    }

    function drawNumbers(scene) {
        const xs = [
            185, 245, 304, 364, 422, 481,
            656, 716, 775, 834, 893, 1008
        ];

        const topLabels = [
            "13", "14", "15", "16", "17", "18",
            "19", "20", "21", "22", "23", "24"
        ];

        const bottomLabels = [
            "12", "11", "10", "9", "8", "7",
            "6", "5", "4", "3", "2", "1"
        ];

        xs.forEach((x, i) => {
            scene.add.text(x, 22, topLabels[i], {
                fontFamily: "Georgia",
                fontSize: "17px",
                color: "#f0cf91",
                fontStyle: "bold",
                stroke: "#30180d",
                strokeThickness: 3
            }).setOrigin(0.5).setDepth(2);

            scene.add.text(x, 652, bottomLabels[i], {
                fontFamily: "Georgia",
                fontSize: "17px",
                color: "#f0cf91",
                fontStyle: "bold",
                stroke: "#30180d",
                strokeThickness: 3
            }).setOrigin(0.5).setDepth(2);
        });
    }

    function createCheckerTextures(scene) {
        makeCheckerTexture(scene, "checker-white", false);
        makeCheckerTexture(scene, "checker-black", true);
    }

    function makeCheckerTexture(scene, key, dark) {
        const size = 160;

        const texture = scene.textures.createCanvas(
            key, size, size
        );

        const c = texture.getContext();

        c.clearRect(0, 0, size, size);

        c.save();
        c.shadowColor = "rgba(0,0,0,0.75)";
        c.shadowBlur = 15;
        c.shadowOffsetY = 9;

        c.beginPath();
        c.ellipse(80, 79, 62, 62, 0, 0, Math.PI * 2);
        c.fillStyle = dark ? "#151311" : "#bca47f";
        c.fill();

        c.restore();

        const side = c.createLinearGradient(20, 35, 140, 130);

        if (dark) {
            side.addColorStop(0, "#77736c");
            side.addColorStop(.3, "#292724");
            side.addColorStop(1, "#050505");
        } else {
            side.addColorStop(0, "#fff2d5");
            side.addColorStop(.45, "#c9b18a");
            side.addColorStop(1, "#786044");
        }

        c.beginPath();
        c.ellipse(80, 79, 61, 61, 0, 0, Math.PI * 2);
        c.fillStyle = side;
        c.fill();

        const face = c.createRadialGradient(
            55, 43, 4, 80, 78, 65
        );

        if (dark) {
            face.addColorStop(0, "#88857f");
            face.addColorStop(.25, "#55524e");
            face.addColorStop(.7, "#242321");
            face.addColorStop(1, "#080807");
        } else {
            face.addColorStop(0, "#ffffff");
            face.addColorStop(.3, "#fff3d9");
            face.addColorStop(.72, "#e0cba5");
            face.addColorStop(1, "#a88b60");
        }

        c.beginPath();
        c.ellipse(80, 72, 57, 57, 0, 0, Math.PI * 2);
        c.fillStyle = face;
        c.fill();

        c.beginPath();
        c.ellipse(80, 72, 48, 48, 0, 0, Math.PI * 2);
        c.lineWidth = 3;
        c.strokeStyle = dark ? "#aaa69b88" : "#fff9e7";
        c.stroke();

        c.beginPath();
        c.ellipse(80, 72, 42, 42, 0, 0, Math.PI * 2);
        c.lineWidth = 2;
        c.strokeStyle = dark ? "#00000088" : "#b69a7088";
        c.stroke();

        const shine = c.createRadialGradient(
            54, 42, 2, 54, 42, 38
        );

        shine.addColorStop(
            0, dark ? "#ffffff55" : "#ffffffcc"
        );

        shine.addColorStop(1, "#ffffff00");

        c.fillStyle = shine;
        c.beginPath();
        c.ellipse(54, 42, 34, 22, -.5, 0, Math.PI * 2);
        c.fill();

        texture.refresh();
    }

    function createCheckerStack(scene, point, color, count) {
        const isBottom = point === 12;

        const x = isBottom ? 185 : 1008;
        const startY = isBottom ? 602 : 54;
        const step = 12.5;
        const direction = isBottom ? -1 : 1;

        for (let i = 0; i < count; i++) {
            const y = startY + direction * i * step;

            const checker = scene.add.image(
                x,
                y,
                color === "white"
                    ? "checker-white"
                    : "checker-black"
            );

            checker.setDisplaySize(43, 43);
            checker.setDepth(10 + i);
            checker.setInteractive({ useHandCursor: true });

            checker.on("pointerdown", () => {
                scene.tweens.add({
                    targets: checker,
                    y: y - 8,
                    duration: 120,
                    yoyo: true,
                    ease: "Sine.easeOut"
                });
            });

            checkerObjects.push(checker);
        }
    }

    window.nardiGame = new Phaser.Game(config);
}

