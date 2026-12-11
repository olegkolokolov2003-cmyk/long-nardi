
(() => {
    "use strict";

    const socket = window.nardiSocket;

    if (!socket || typeof Phaser === "undefined") {
        console.error("Не загружен Socket.IO или Phaser.");
        return;
    }

    const WIDTH = 1200;
    const HEIGHT = 680;

    const COLORS = {
        woodDark: 0x28150d,
        wood: 0x674027,
        woodLight: 0xa87543,
        felt: 0x153b32,
        feltLight: 0x205244,
        cream: 0xf2e5ca,
        gold: 0xd9b477,
        white: 0xf4e7cd,
        black: 0x242729,
        selected: 0xffd36b
    };

    let gameInstance = null;
    let boardScene = null;
    let selectedPoint = null;
    let currentState = null;
    let gameStarted = false;

    const container = document.getElementById("board-container");

    if (!container) {
        console.error("Не найден board-container.");
        return;
    }

    container.style.aspectRatio = "1200 / 680";
    container.style.width = "100%";

    function pointPosition(point) {
        let x;
        let y;
        let side;

        if (point >= 1 && point <= 6) {
            x = 520 - (point - 1) * 65;
            y = 625;
            side = "bottom";
        } else if (point >= 7 && point <= 12) {
            x = 680 + (point - 7) * 65;
            y = 625;
            side = "bottom";
        } else if (point >= 13 && point <= 18) {
            x = 1010 - (point - 13) * 65;
            y = 55;
            side = "top";
        } else {
            x = 120 + (point - 19) * 65;
            y = 55;
            side = "top";
        }

        return { x, y, side };
    }

    function getDestination(start, die) {
        return ((start - 1 - die + 24) % 24) + 1;
    }

    function showMessage(message) {
        const element = document.getElementById("game-message");

        if (element) {
            element.textContent = message;
        }
    }

    function createGame() {
        if (gameInstance) {
            return;
        }

        class NardiScene extends Phaser.Scene {
            constructor() {
                super("NardiBoard");
                this.dynamicObjects = [];
                this.pointZones = [];
            }

            create() {
                boardScene = this;

                this.drawBoard();
                this.createPointZones();

                if (currentState) {
                    this.renderState(currentState);
                }
            }

            drawBoard() {
                const graphics = this.add.graphics();

                // Тень доски.
                graphics.fillStyle(0x000000, 0.3);
                graphics.fillRoundedRect(
                    23, 24, WIDTH - 46, HEIGHT - 48, 18
                );

                // Внешняя деревянная рама.
                graphics.fillStyle(COLORS.woodDark);
                graphics.fillRoundedRect(
                    18, 14, WIDTH - 36, HEIGHT - 42, 18
                );

                graphics.lineStyle(7, COLORS.woodLight, 0.9);
                graphics.strokeRoundedRect(
                    23, 19, WIDTH - 46, HEIGHT - 52, 14
                );

                // Внутреннее поле.
                graphics.fillStyle(COLORS.felt);
                graphics.fillRect(48, 42, WIDTH - 96, HEIGHT - 96);

                graphics.lineStyle(2, 0x0b241e, 0.9);
                graphics.strokeRect(
                    48, 42, WIDTH - 96, HEIGHT - 96
                );

                // Центральная планка.
                graphics.fillStyle(COLORS.woodDark);
                graphics.fillRect(552, 42, 96, HEIGHT - 96);

                graphics.fillStyle(COLORS.wood);
                graphics.fillRect(560, 48, 80, HEIGHT - 108);

                graphics.lineStyle(2, COLORS.gold, 0.35);
                graphics.strokeRect(560, 48, 80, HEIGHT - 108);

                // Разделение игрового поля.
                graphics.lineStyle(2, COLORS.gold, 0.25);
                graphics.lineBetween(48, 340, 1152, 340);

                // Треугольники.
                for (let point = 1; point <= 24; point++) {
                    this.drawPoint(graphics, point);
                }

                // Декоративные края.
                graphics.lineStyle(2, COLORS.gold, 0.55);
                graphics.strokeRect(38, 32, WIDTH - 76, HEIGHT - 72);

                this.add.text(600, 328, "LONG NARDI", {
                    fontFamily: "Georgia",
                    fontSize: "13px",
                    color: "#d9b477",
                    fontStyle: "bold",
                    letterSpacing: 3
                }).setOrigin(0.5);

                // Центральные декоративные элементы.
                graphics.fillStyle(COLORS.gold, 0.55);
                graphics.fillCircle(600, 295, 3);
                graphics.fillCircle(600, 385, 3);
            }

            drawPoint(graphics, point) {
                const pos = pointPosition(point);

                const half = 27;
                const baseY = pos.side === "top" ? 48 : 632;
                const tipY = pos.side === "top" ? 322 : 358;

                const color =
                    point % 2 === 0
                        ? 0x9b6240
                        : 0xe0c18c;

                graphics.fillStyle(color, 0.95);
                graphics.beginPath();

                graphics.moveTo(pos.x - half, baseY);
                graphics.lineTo(pos.x + half, baseY);
                graphics.lineTo(pos.x, tipY);
                graphics.closePath();
                graphics.fillPath();

                graphics.lineStyle(1, 0x24150e, 0.55);
                graphics.beginPath();
                graphics.moveTo(pos.x - half, baseY);
                graphics.lineTo(pos.x, tipY);
                graphics.lineTo(pos.x + half, baseY);
                graphics.strokePath();

                const numberY =
                    pos.side === "top" ? 25 : 651;

                this.add.text(pos.x, numberY, String(point), {
                    fontFamily: "Arial",
                    fontSize: "12px",
                    color: "#e5d1a9",
                    fontStyle: "bold"
                }).setOrigin(0.5);
            }

            createPointZones() {
                for (let point = 1; point <= 24; point++) {
                    const pos = pointPosition(point);

                    const zoneY =
                        pos.side === "top" ? 185 : 495;

                    const zone = this.add.zone(
                        pos.x,
                        zoneY,
                        58,
                        300
                    );

                    zone.setInteractive(
                        new Phaser.Geom.Rectangle(
                            -29, -150, 58, 300
                        ),
                        Phaser.Geom.Rectangle.Contains
                    );

                    zone.on("pointerdown", () => {
                        this.handlePointClick(point);
                    });

                    this.pointZones.push(zone);
                }
            }

            handlePointClick(point) {
                if (!currentState) return;

                const game = currentState.game;
                const player = currentState.player;

                if (!game || game.status !== "playing") {
                    return;
                }

                if (game.turn !== player) {
                    showMessage("Сейчас ход соперника.");
                    return;
                }

                if (!game.dice || !game.dice.length) {
                    showMessage("Сначала брось кости.");
                    return;
                }

                const ownCount = game.board[point - 1][player];

                if (selectedPoint === null) {
                    if (ownCount > 0) {
                        selectedPoint = point;
                        this.renderState(currentState);
                        showMessage("Выбери пункт назначения.");
                    }

                    return;
                }

                if (selectedPoint === point) {
                    selectedPoint = null;
                    this.renderState(currentState);
                    showMessage("");
                    return;
                }

                if (ownCount > 0) {
                    selectedPoint = point;
                    this.renderState(currentState);
                    showMessage("Выбери пункт назначения.");
                    return;
                }

                const distance = (selectedPoint - point + 24) % 24;
                const dice = game.dice;

                if (distance < 1 || distance > 6) {
                    showMessage("Этот пункт не соответствует выпавшим костям.");
                    return;
                }

                if (!dice.includes(distance)) {
                    showMessage("Для такого хода нет подходящей кости.");
                    return;
                }

                const opponent =
                    player === "white" ? "black" : "white";

                if (game.board[point - 1][opponent] > 0) {
                    showMessage("Пункт занят соперником.");
                    return;
                }

                socket.emit("move_checker", {
                    from: selectedPoint,
                    die: distance
                });

                selectedPoint = null;
                this.renderState(currentState);
                showMessage("Отправляем ход...");
            }

            clearDynamicObjects() {
                for (const object of this.dynamicObjects) {
                    object.destroy();
                }

                this.dynamicObjects = [];
            }

            addDynamic(object) {
                this.dynamicObjects.push(object);
                return object;
            }

            renderState(data) {
                if (!data || !data.game) return;

                currentState = data;
                const game = data.game;
                const player = data.player;

                this.clearDynamicObjects();

                for (let point = 1; point <= 24; point++) {
                    const position = pointPosition(point);
                    const stack = game.board[point - 1];

                    this.drawCheckerStack(
                        point,
                        position,
                        stack.white,
                        "white",
                        point === selectedPoint
                    );

                    this.drawCheckerStack(
                        point,
                        position,
                        stack.black,
                        "black",
                        point === selectedPoint
                    );
                }

                this.drawOffCounters(game);

                if (
                    selectedPoint !== null &&
                    game.board[selectedPoint - 1][player] <= 0
                ) {
                    selectedPoint = null;
                }
            }

            drawCheckerStack(point, position, count, color, selected) {
                if (!count) return;

                const graphics = this.add.graphics();
                this.addDynamic(graphics);

                const visible = Math.min(count, 12);
                const spacing = 18;

                for (let i = 0; i < visible; i++) {
                    const y =
                        position.side === "top"
                            ? 78 + i * spacing
                            : 602 - i * spacing;

                    const fill =
                        color === "white"
                            ? COLORS.white
                            : COLORS.black;

                    const outline =
                        color === "white"
                            ? 0xc3a978
                            : 0x777777;

                    graphics.fillStyle(0x000000, 0.25);
                    graphics.fillCircle(
                        position.x + 2,
                        y + 3,
                        23
                    );

                    graphics.fillStyle(fill);
                    graphics.fillCircle(position.x, y, 22);

                    graphics.lineStyle(
                        selected ? 4 : 2,
                        selected ? COLORS.selected : outline,
                        1
                    );

                    graphics.strokeCircle(position.x, y, 22);

                    graphics.lineStyle(1, 0x9a8b70, 0.5);
                    graphics.strokeCircle(position.x, y, 16);

                    if (selected && i === visible - 1) {
                        graphics.lineStyle(
                            3,
                            COLORS.selected,
                            0.9
                        );
                        graphics.strokeCircle(position.x, y, 26);
                    }
                }

                if (count > visible || count > 1) {
                    const y =
                        position.side === "top"
                            ? 78 + (visible - 1) * spacing
                            : 602 - (visible - 1) * spacing;

                    const label = this.add.text(
                        position.x + 20,
                        y,
                        String(count),
                        {
                            fontFamily: "Arial",
                            fontSize: "13px",
                            fontStyle: "bold",
                            color: color === "white" ? "#20190f" : "#ffffff",
                            backgroundColor: color === "white"
                                ? "#e5cda0"
                                : "#343a3b",
                            padding: {
                                left: 4,
                                right: 4,
                                top: 2,
                                bottom: 2
                            }
                        }
                    ).setOrigin(0.5);

                    this.addDynamic(label);
                }
            }

            drawOffCounters(game) {
                const whiteOff = game.off.white || 0;
                const blackOff = game.off.black || 0;

                const whiteText = this.add.text(
                    600, 82,
                    "СНЯТО: " + whiteOff,
                    {
                        fontFamily: "Arial",
                        fontSize: "11px",
                        color: "#f2e5ca"
                    }
                ).setOrigin(0.5);

                const blackText = this.add.text(
                    600, 598,
                    "СНЯТО: " + blackOff,
                    {
                        fontFamily: "Arial",
                        fontSize: "11px",
                        color: "#f2e5ca"
                    }
                ).setOrigin(0.5);

                this.addDynamic(whiteText);
                this.addDynamic(blackText);
            }
        }

        gameInstance = new Phaser.Game({
            type: Phaser.AUTO,
            width: WIDTH,
            height: HEIGHT,
            parent: "board-container",
            backgroundColor: "#153b32",
            transparent: false,
            antialias: true,
            scale: {
                mode: Phaser.Scale.FIT,
                autoCenter: Phaser.Scale.CENTER_BOTH,
                width: WIDTH,
                height: HEIGHT
            },
            scene: [NardiScene]
        });

        gameStarted = true;
    }

    function updateBoard(data) {
        currentState = data;

        if (!gameStarted) {
            createGame();
            return;
        }

        if (boardScene) {
            boardScene.renderState(data);
        }
    }

    socket.on("game_state", (data) => {
        updateBoard(data);
    });

    socket.on("game_created", () => {
        selectedPoint = null;
        createGame();
    });

    socket.on("game_joined", () => {
        selectedPoint = null;
        createGame();
    });

    socket.on("game_error", (data) => {
        showMessage(data.message || "Ошибка игры.");
    });

    socket.on("opponent_disconnected", () => {
        showMessage("Соперник отключился.");
    });

    document.getElementById("roll-dice").addEventListener(
        "click",
        () => {
            selectedPoint = null;
        }
    );

    document.getElementById("back-to-menu").addEventListener(
        "click",
        () => {
            selectedPoint = null;
        }
    );

})();

