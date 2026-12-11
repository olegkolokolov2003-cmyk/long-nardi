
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
        cream: 0xf2e5ca,
        gold: 0xd9b477,
        white: 0xf4e7cd,
        black: 0x242729,
        selected: 0xffd36b,
        legal: 0x55e6a5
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

    function getLegalMoves() {
        if (!currentState) return [];

        return (
            currentState.legal_moves ||
            currentState.game?.legal_moves ||
            []
        );
    }

    function getProgress(player, point) {
        const head = player === "white" ? 12 : 24;
        return (head - point + 24) % 24;
    }

    function isInHome(player, point) {
        return getProgress(player, point) >= 18;
    }

    function allInHome(game, player) {
        for (let point = 1; point <= 24; point++) {
            if (
                game.board[point - 1][player] > 0 &&
                !isInHome(player, point)
            ) {
                return false;
            }
        }

        return true;
    }

    function isBearingOff(game, player, move) {
        if (!allInHome(game, player)) return false;
        if (!isInHome(player, move.from)) return false;

        const progress = getProgress(player, move.from);
        const distance = 24 - progress;

        return move.die >= distance;
    }

    function showMessage(message) {
        const element = document.getElementById("game-message");

        if (element) {
            element.textContent = message;
        }
    }

    function createGame() {
        if (gameInstance) return;

        class NardiScene extends Phaser.Scene {
            constructor() {
                super("NardiBoard");
                this.dynamicObjects = [];
            }

            create() {
                boardScene = this;

                this.drawBoard();
                this.createPointZones();
                this.createOffZones();

                if (currentState) {
                    this.renderState(currentState);
                }
            }

            drawBoard() {
                const graphics = this.add.graphics();

                graphics.fillStyle(0x000000, 0.3);
                graphics.fillRoundedRect(
                    23, 24, WIDTH - 46, HEIGHT - 48, 18
                );

                graphics.fillStyle(COLORS.woodDark);
                graphics.fillRoundedRect(
                    18, 14, WIDTH - 36, HEIGHT - 42, 18
                );

                graphics.lineStyle(7, COLORS.woodLight, 0.9);
                graphics.strokeRoundedRect(
                    23, 19, WIDTH - 46, HEIGHT - 52, 14
                );

                graphics.fillStyle(COLORS.felt);
                graphics.fillRect(48, 42, WIDTH - 96, HEIGHT - 96);

                graphics.lineStyle(2, 0x0b241e, 0.9);
                graphics.strokeRect(
                    48, 42, WIDTH - 96, HEIGHT - 96
                );

                graphics.fillStyle(COLORS.woodDark);
                graphics.fillRect(552, 42, 96, HEIGHT - 96);

                graphics.fillStyle(COLORS.wood);
                graphics.fillRect(560, 48, 80, HEIGHT - 108);

                graphics.lineStyle(2, COLORS.gold, 0.35);
                graphics.strokeRect(560, 48, 80, HEIGHT - 108);

                graphics.lineStyle(2, COLORS.gold, 0.25);
                graphics.lineBetween(48, 340, 1152, 340);

                for (let point = 1; point <= 24; point++) {
                    this.drawPoint(graphics, point);
                }

                graphics.lineStyle(2, COLORS.gold, 0.55);
                graphics.strokeRect(38, 32, WIDTH - 76, HEIGHT - 72);

                this.add.text(600, 328, "LONG NARDI", {
                    fontFamily: "Georgia",
                    fontSize: "13px",
                    color: "#d9b477",
                    fontStyle: "bold",
                    letterSpacing: 3
                }).setOrigin(0.5);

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
                }
            }

            createOffZones() {
                const whiteZone = this.add.zone(600, 145, 78, 70);
                whiteZone.setInteractive();
                whiteZone.on("pointerdown", () => {
                    this.handleBearOffClick("white");
                });

                const blackZone = this.add.zone(600, 535, 78, 70);
                blackZone.setInteractive();
                blackZone.on("pointerdown", () => {
                    this.handleBearOffClick("black");
                });
            }

            handlePointClick(point) {
                if (!currentState) return;

                const game = currentState.game;
                const player = currentState.player;

                if (!game || game.status !== "playing") return;

                if (game.turn !== player) {
                    showMessage("Сейчас ход соперника.");
                    return;
                }

                if (!game.dice || !game.dice.length) {
                    showMessage("Сначала брось кости.");
                    return;
                }

                const legalMoves = getLegalMoves();
                const ownCount = game.board[point - 1][player];

                if (selectedPoint === null) {
                    if (ownCount > 0) {
                        this.selectPoint(point, legalMoves);
                    }
                    return;
                }

                if (selectedPoint === point) {
                    selectedPoint = null;
                    this.renderState(currentState);
                    showMessage("");
                    return;
                }

                const matchingMove = legalMoves.find(move => {
                    return (
                        move.from === selectedPoint &&
                        !isBearingOff(game, player, move) &&
                        getDestination(move.from, move.die) === point
                    );
                });

                // Сначала проверяем, является ли нажатый пункт
                // допустимым местом назначения.
                if (matchingMove) {
                    this.sendMove(matchingMove);
                    return;
                }

                // Если это своя шашка, можно выбрать её вместо
                // предыдущей, но только при наличии допустимого хода.
                if (ownCount > 0) {
                    this.selectPoint(point, legalMoves);
                    return;
                }

                showMessage("Этот ход запрещён правилами.");
            }

            selectPoint(point, legalMoves) {
                const available = legalMoves.filter(
                    move => move.from === point
                );

                if (!available.length) {
                    showMessage("С этой шашки сейчас нельзя ходить.");
                    return;
                }

                selectedPoint = point;
                this.renderState(currentState);
                showMessage("Выбери подсвеченный пункт назначения.");
            }

            handleBearOffClick(player) {
                if (!currentState) return;

                const game = currentState.game;

                if (
                    !game ||
                    game.status !== "playing" ||
                    game.turn !== currentState.player ||
                    player !== currentState.player
                ) {
                    return;
                }

                if (selectedPoint === null) {
                    showMessage("Сначала выбери шашку.");
                    return;
                }

                const move = getLegalMoves().find(candidate => {
                    return (
                        candidate.from === selectedPoint &&
                        isBearingOff(game, player, candidate)
                    );
                });

                if (!move) {
                    showMessage("Эту шашку пока нельзя снять.");
                    return;
                }

                this.sendMove(move);
            }

            sendMove(move) {
                socket.emit("move_checker", {
                    from: move.from,
                    die: move.die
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

                if (
                    selectedPoint !== null &&
                    game.board[selectedPoint - 1][player] <= 0
                ) {
                    selectedPoint = null;
                }

                this.drawLegalHints(game, player);

                for (let point = 1; point <= 24; point++) {
                    const position = pointPosition(point);
                    const stack = game.board[point - 1];

                    this.drawCheckerStack(
                        position,
                        stack.white,
                        "white",
                        point === selectedPoint
                    );

                    this.drawCheckerStack(
                        position,
                        stack.black,
                        "black",
                        point === selectedPoint
                    );
                }

                this.drawOffCounters(game, player);
            }

            drawLegalHints(game, player) {
                if (
                    game.status !== "playing" ||
                    game.turn !== player
                ) {
                    return;
                }

                const moves = getLegalMoves();
                const graphics = this.add.graphics();

                if (selectedPoint !== null) {
                    const selectedMoves = moves.filter(
                        move => move.from === selectedPoint
                    );

                    for (const move of selectedMoves) {
                        if (isBearingOff(game, player, move)) {
                            const y =
                                player === "white" ? 145 : 535;

                            graphics.lineStyle(
                                4,
                                COLORS.legal,
                                1
                            );

                            graphics.strokeRoundedRect(
                                559, y - 32, 82, 64, 10
                            );

                            continue;
                        }

                        const destination = getDestination(
                            move.from,
                            move.die
                        );

                        const pos = pointPosition(destination);

                        graphics.lineStyle(
                            4,
                            COLORS.legal,
                            0.95
                        );

                        graphics.strokeCircle(
                            pos.x,
                            pos.side === "top" ? 185 : 495,
                            25
                        );

                        graphics.fillStyle(
                            COLORS.legal,
                            0.8
                        );

                        graphics.fillCircle(
                            pos.x,
                            pos.side === "top" ? 185 : 495,
                            5
                        );
                    }
                } else {
                    for (const move of moves) {
                        const pos = pointPosition(move.from);

                        graphics.lineStyle(
                            3,
                            COLORS.gold,
                            0.9
                        );

                        graphics.strokeCircle(
                            pos.x,
                            pos.side === "top" ? 185 : 495,
                            25
                        );
                    }
                }

                this.addDynamic(graphics);
            }

            drawCheckerStack(position, count, color, selected) {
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

                        graphics.strokeCircle(
                            position.x,
                            y,
                            26
                        );
                    }
                }

                if (count > 1) {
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
                            color: color === "white"
                                ? "#20190f"
                                : "#ffffff",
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

            drawOffCounters(game, player) {
                const whiteOff = game.off.white || 0;
                const blackOff = game.off.black || 0;

                const whiteText = this.add.text(
                    600,
                    82,
                    "СНЯТО: " + whiteOff,
                    {
                        fontFamily: "Arial",
                        fontSize: "11px",
                        color: "#f2e5ca"
                    }
                ).setOrigin(0.5);

                const blackText = this.add.text(
                    600,
                    598,
                    "СНЯТО: " + blackOff,
                    {
                        fontFamily: "Arial",
                        fontSize: "11px",
                        color: "#f2e5ca"
                    }
                ).setOrigin(0.5);

                this.addDynamic(whiteText);
                this.addDynamic(blackText);

                const activeY =
                    player === "white" ? 145 : 535;

                const activeColor =
                    player === "white"
                        ? COLORS.white
                        : COLORS.black;

                const tray = this.add.graphics();

                tray.fillStyle(0x000000, 0.18);
                tray.fillRoundedRect(
                    565,
                    activeY - 28,
                    70,
                    56,
                    8
                );

                tray.lineStyle(2, COLORS.gold, 0.65);
                tray.strokeRoundedRect(
                    565,
                    activeY - 28,
                    70,
                    56,
                    8
                );

                tray.fillStyle(activeColor, 0.8);
                tray.fillCircle(600, activeY, 15);

                this.addDynamic(tray);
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

    socket.on("game_state", data => {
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

    socket.on("game_error", data => {
        showMessage(data.message || "Ошибка игры.");
    });

    socket.on("opponent_disconnected", () => {
        showMessage("Соперник отключился.");
    });

    const rollButton = document.getElementById("roll-dice");

    if (rollButton) {
        rollButton.addEventListener("click", () => {
            selectedPoint = null;

            if (boardScene && currentState) {
                boardScene.renderState(currentState);
            }
        });
    }

    const backButton = document.getElementById("back-to-menu");

    if (backButton) {
        backButton.addEventListener("click", () => {
            selectedPoint = null;
        });
    }
})();
