
function startGame() {
    if (typeof Phaser === "undefined") {
        alert("Не загрузился Phaser. Проверь подключение движка в index.html.");
        return;
    }

    const oldStyle = document.getElementById("nardi-phaser-style");
    if (oldStyle) oldStyle.remove();

    const style = document.createElement("style");
    style.id = "nardi-phaser-style";
    style.textContent = `
        * { box-sizing: border-box; }

        body {
            margin: 0;
            background: #100b08;
            color: #f1dfbd;
            font-family: Georgia, serif;
        }

     .nardi-app {
    width: 100%;
    height: 100dvh;
    min-height: 600px;
    padding: 10px 18px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    background:
        radial-gradient(ellipse at 50% 35%, #392318, #120c08 75%);
}

        .nardi-header {
            max-width: 1250px;
            margin: 0 auto 15px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
        }

        .nardi-brand {
            font-size: clamp(21px, 3vw, 36px);
            font-weight: bold;
            letter-spacing: 4px;
            color: #e8c184;
            text-shadow: 0 2px 12px #000;
        }

        .nardi-sub {
            font-size: 10px;
            letter-spacing: 4px;
            color: #a88a61;
            margin-top: 4px;
        }

        .nardi-turn {
            padding: 10px 20px;
            border: 1px solid #876039;
            border-radius: 8px;
            background: linear-gradient(145deg,#302016,#130e0a);
            text-align: center;
            font-size: 12px;
        }

        .nardi-turn strong {
            display: block;
            margin-top: 4px;
            font-size: 17px;
            color: #f4d7a5;
        }

        .nardi-opponent {
            max-width: 1250px;
            margin: 0 auto 9px;
            padding: 9px 14px;
            border: 1px solid #67472e;
            border-radius: 6px;
            background: #1b120d;
            color: #c6a77d;
            font-size: 12px;
            letter-spacing: 2px;
        }

        .nardi-layout {
    width: 100%;
    max-width: none;
    flex: 1;
    min-height: 0;
    margin: 0 auto;
    display: flex;
    justify-content: center;
    align-items: center;
}

#nardi-stage {
    width: min(100%, calc((100dvh - 190px) * 1672 / 941));
    max-height: calc(100dvh - 190px);
    aspect-ratio: 1672 / 941;
    overflow: hidden;
    border: 5px solid #704329;
    border-radius: 12px;
    background: #142c23;
    box-shadow:
        0 25px 65px #000c,
        0 0 0 2px #c28b51,
        inset 0 0 20px #000;
}

#nardi-stage canvas {
    display: block;
    width: 100% !important;
    height: 100% !important;
}

        #nardi-stage canvas {
            display: block;
            width: 100% !important;
            height: 100% !important;
            object-fit: contain;
        }

        .nardi-controls {
            max-width: 1250px;
            margin: 17px auto 0;
            padding: 15px;
            display: flex;
            justify-content: center;
            align-items: center;
            flex-wrap: wrap;
            gap: 20px;
            border: 1px solid #67472e;
            border-radius: 9px;
            background: linear-gradient(145deg,#26180f,#120d09);
        }

        .nardi-dice {
            display: flex;
            gap: 10px;
        }

        .nardi-die {
            width: 53px;
            height: 53px;
        }

        .nardi-die canvas {
            width: 100%;
            height: 100%;
        }

        .nardi-message {
            min-width: 145px;
        }

        .nardi-message strong {
            display: block;
            color: #f1d29b;
            font-size: 14px;
        }

        .nardi-message small {
            display: block;
            margin-top: 5px;
            color: #a18a6c;
            font-size: 11px;
        }

        .nardi-roll, .nardi-menu {
            padding: 14px 22px;
            border-radius: 7px;
            border: 1px solid #e0b36b;
            background: linear-gradient(145deg,#e2bb78,#8e592b);
            color: #29170b;
            font-weight: bold;
            letter-spacing: 1px;
            cursor: pointer;
            box-shadow: 0 5px 15px #0008;
        }

        .nardi-menu {
            border-color: #73573a;
            background: #24180f;
            color: #d8bd94;
        }

        @media(max-width:600px) {
            .nardi-app {
    height: auto;
    min-height: 100dvh;
    overflow: auto;
    padding: 9px 5px;
}

.nardi-layout {
    flex: none;
}

#nardi-stage {
    width: 100%;
    max-height: none;
}
            .nardi-brand { letter-spacing: 2px; }
            .nardi-sub { letter-spacing: 2px; font-size: 8px; }
            .nardi-turn { padding: 8px 10px; }
            .nardi-opponent { margin-bottom: 6px; }
            #nardi-stage { border-width: 3px; border-radius: 6px; }
            .nardi-controls { gap: 11px; padding: 10px 5px; }
            .nardi-die { width: 42px; height: 42px; }
            .nardi-roll { padding: 12px 14px; font-size: 11px; }
            .nardi-menu { padding: 12px; font-size: 11px; }
            .nardi-message { min-width: 105px; }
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

        <div class="nardi-opponent">● СОПЕРНИК · ЧЁРНЫЕ</div>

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

            <button class="nardi-roll" id="nardi-roll">БРОСИТЬ КУБИКИ</button>
            <button class="nardi-menu" id="nardi-menu">ВЕРНУТЬСЯ В МЕНЮ</button>
        </section>
    `;

    document.body.replaceChildren(app);

    document.getElementById("nardi-menu").onclick = () => location.reload();

    const BASE_W = 1200;
    const BASE_H = 675;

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

    let game = new Phaser.Game(config);
    let sceneRef;
    let checkerObjects = [];
    let diceObjects = [];

    function preload() {
        this.load.image("board", "/static/board.webp");
    }

    function create() {
        sceneRef = this;

        const board = this.add.image(BASE_W / 2, BASE_H / 2, "board");
        board.setDisplaySize(BASE_W, BASE_H);
        board.setDepth(0);

        drawNumbers(this);
        createCheckerTextures(this);
        createDiceTextures(this);

        // Стартовые головы длинных нард.
        // 15 белых на пункте 12, 15 чёрных на пункте 24.
        createCheckerStack(this, 12, "white", 15);
        createCheckerStack(this, 24, "black", 15);

        // Декоративная центральная планка и мягкая тень.
        const bar = this.add.rectangle(
            600, 337, 5, 590, 0x000000, 0.16
        );
        bar.setDepth(1);

        this.scale.on("resize", () => {
            this.children.each(child => {
                if (child.setPosition && child.getData("boardObject")) {
                    const nx = child.getData("nx");
                    const ny = child.getData("ny");
                    child.setPosition(nx * BASE_W, ny * BASE_H);
                }
            });
        });
    }

    function drawNumbers(scene) {
        const xs = [
            185, 245, 304, 364, 422, 481,
            656, 716, 775, 834, 893, 1008
        ];

        const topLabels = [
            "13","14","15","16","17","18",
            "19","20","21","22","23","24"
        ];

        const bottomLabels = [
            "12","11","10","9","8","7",
            "6","5","4","3","2","1"
        ];

        xs.forEach((x, i) => {
            const top = scene.add.text(x, 22, topLabels[i], {
                fontFamily: "Georgia",
                fontSize: "17px",
                color: "#f0cf91",
                fontStyle: "bold",
                stroke: "#30180d",
                strokeThickness: 3
            }).setOrigin(0.5);

            top.setDepth(2);

            const bottom = scene.add.text(x, 652, bottomLabels[i], {
                fontFamily: "Georgia",
                fontSize: "17px",
                color: "#f0cf91",
                fontStyle: "bold",
                stroke: "#30180d",
                strokeThickness: 3
            }).setOrigin(0.5);

            bottom.setDepth(2);
        });
    }

    function createCheckerTextures(scene) {
        makeCheckerTexture(scene, "checker-white", false);
        makeCheckerTexture(scene, "checker-black", true);
    }

    function makeCheckerTexture(scene, key, dark) {
        const size = 160;
        const texture = scene.textures.createCanvas(key, size, size);
        const c = texture.getContext();

        c.clearRect(0, 0, size, size);

        // Контактная тень.
        c.save();
        c.shadowColor = "rgba(0,0,0,0.75)";
        c.shadowBlur = 15;
        c.shadowOffsetY = 9;
        c.beginPath();
        c.ellipse(80, 79, 62, 62, 0, 0, Math.PI * 2);
        c.fillStyle = dark ? "#151311" : "#bca47f";
        c.fill();
        c.restore();

        // Боковая кромка шашки.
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

        // Верхняя поверхность.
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

        // Декоративный ободок.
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

        // Световой блик.
        const shine = c.createRadialGradient(54, 42, 2, 54, 42, 38);
        shine.addColorStop(0, dark ? "#ffffff55" : "#ffffffcc");
        shine.addColorStop(1, "#ffffff00");

        c.fillStyle = shine;
        c.beginPath();
        c.ellipse(54, 42, 34, 22, -.5, 0, Math.PI * 2);
        c.fill();

        texture.refresh();
    }

    function createDiceTextures(scene) {
        for (let value = 1; value <= 6; value++) {
            makeDieTexture(scene, "die-" + value, value);
        }
    }

    function makeDieTexture(scene, key, value) {
        const size = 160;
        const texture = scene.textures.createCanvas(key, size, size);
        const c = texture.getContext();

        c.clearRect(0, 0, size, size);

        // Тень.
        c.save();
        c.shadowColor = "#000b";
        c.shadowBlur = 18;
        c.shadowOffsetY = 10;

        roundedPath(c, 20, 19, 120, 120, 20);

        const side = c.createLinearGradient(25, 30, 130, 150);
        side.addColorStop(0, "#d3c3a4");
        side.addColorStop(1, "#73634c");

        c.fillStyle = side;
        c.fill();
        c.restore();

        // Верхняя грань.
        roundedPath(c, 20, 14, 120, 120, 20);

        const face = c.createLinearGradient(25, 15, 125, 135);
        face.addColorStop(0, "#fffef7");
        face.addColorStop(.55, "#eee2c9");
        face.addColorStop(1, "#c3b08d");

        c.fillStyle = face;
        c.fill();

        c.lineWidth = 3;
        c.strokeStyle = "#fff8e6";
        c.stroke();

        const positions = {
            1: [[80, 74]],
            2: [[48, 43], [112, 105]],
            3: [[48, 43], [80, 74], [112, 105]],
            4: [[48, 43], [112, 43], [48, 105], [112, 105]],
            5: [[48, 43], [112, 43], [80, 74], [48, 105], [112, 105]],
            6: [[48, 40], [112, 40], [48, 74], [112, 74], [48, 108], [112, 108]]
        };

        positions[value].forEach(([x, y]) => {
            const pip = c.createRadialGradient(
                x - 3, y - 3, 1, x, y, 11
            );

            pip.addColorStop(0, "#51402e");
            pip.addColorStop(1, "#120d09");

            c.beginPath();
            c.arc(x, y, 10, 0, Math.PI * 2);
            c.fillStyle = pip;
            c.fill();
        });

        texture.refresh();
    }

    function roundedPath(c, x, y, w, h, r) {
        c.beginPath();
        c.moveTo(x + r, y);
        c.lineTo(x + w - r, y);
        c.quadraticCurveTo(x + w, y, x + w, y + r);
        c.lineTo(x + w, y + h - r);
        c.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
        c.lineTo(x + r, y + h);
        c.quadraticCurveTo(x, y + h, x, y + h - r);
        c.lineTo(x, y + r);
        c.quadraticCurveTo(x, y, x + r, y);
        c.closePath();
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
                x, y,
                color === "white" ? "checker-white" : "checker-black"
            );

            checker.setDisplaySize(43, 43);
            checker.setDepth(10 + i);
            checker.setInteractive({ useHandCursor: true });

            checker.setData("boardObject", true);
            checker.setData("nx", x / BASE_W);
            checker.setData("ny", y / BASE_H);

            checkerObjects.push(checker);

            checker.on("pointerdown", () => {
                scene.tweens.add({
                    targets: checker,
                    y: y - 8,
                    duration: 120,
                    yoyo: true,
                    ease: "Sine.easeOut"
                });
            });
        }
    }

    function rollDice() {
        const first = Phaser.Math.Between(1, 6);
        const second = Phaser.Math.Between(1, 6);

        const area = document.getElementById("die-one");
        const area2 = document.getElementById("die-two");

        area.innerHTML = "";
        area2.innerHTML = "";

        const values = [first, second];

        [area, area2].forEach((container, index) => {
            const dieGame = new Phaser.Game({
                type: Phaser.CANVAS,
                width: 160,
                height: 160,
                transparent: true,
                parent: container,
                render: { antialias: true },
                scene: {
                    create() {
                        const die = this.add.image(80, 80, "die-" + values[index]);
                        die.setDisplaySize(150, 150);

                        die.setAngle(-12);
                        die.setScale(.65);

                        this.tweens.add({
                            targets: die,
                            angle: 0,
                            scale: 1,
                            duration: 500,
                            ease: "Back.easeOut"
                        });
                    }
                }
            });

            diceObjects.push(dieGame);
        });

        document.getElementById("nardi-status").textContent =
            `Выпало ${first} и ${second}`;

        document.getElementById("nardi-hint").textContent =
            first === second
                ? "Дубль — четыре одинаковых значения"
                : "Ваш бросок завершён";
    }

    document.getElementById("nardi-roll").onclick = rollDice;

    // Первоначальные значения кубиков.
    const first = document.getElementById("die-one");
    const second = document.getElementById("die-two");

    first.textContent = "—";
    second.textContent = "—";
}
