
(() => {
    "use strict";

    const socket = window.nardiSocket;

    if (!socket || typeof Phaser === "undefined") {
        console.error("Не загружен Socket.IO или Phaser.");
        return;
    }

    const WIDTH = 1200;
    const HEIGHT = 680;

    const C = {
        woodDark: 0x211109,
        wood: 0x56331f,
        woodMid: 0x80502f,
        woodLight: 0xb47c48,
        woodGold: 0xd0a66a,
        felt: 0x15382f,
        feltLight: 0x1d493b,
        feltDark: 0x0c261f,
        cream: 0xf3e5c8,
        creamShade: 0xcbb58e,
        black: 0x25292a,
        blackLight: 0x505555,
        gold: 0xe0bd7d,
        selected: 0xffd77b,
        legal: 0x73e2ad,
        shadow: 0x000000
    };

    let gameInstance = null;
    let boardScene = null;
    let selectedPoint = null;
    let currentState = null;
    let gameStarted = false;
    let pendingAction = false;
    let lastTurnKey = null;

    const container = document.getElementById("board-container");
    const rollButton = document.getElementById("roll-dice");
    const finishButton = document.getElementById("finish-turn");

    if (!container) {
        console.error("Не найден board-container.");
        return;
    }

    container.style.width = "100%";
    container.style.aspectRatio = "1200 / 680";

    function pointPosition(point) {
        if (point >= 1 && point <= 6) {
            return {
                x: 520 - (point - 1) * 65,
                y: 625,
                side: "bottom"
            };
        }

        if (point >= 7 && point <= 12) {
            return {
                x: 680 + (point - 7) * 65,
                y: 625,
                side: "bottom"
            };
        }

        if (point >= 13 && point <= 18) {
            return {
                x: 1010 - (point - 13) * 65,
                y: 55,
                side: "top"
            };
        }

        return {
            x: 120 + (point - 19) * 65,
            y: 55,
            side: "top"
        };
    }

    function getDestination(start, die) {
        return ((start - 1 - die + 24) % 24) + 1;
    }

    function getGame() {
        return currentState?.game || null;
    }

    function getLegalMoves() {
        if (!currentState) return [];

        const moves =
            currentState.legal_moves ??
            currentState.game?.legal_moves;

        return Array.isArray(moves) ? moves : [];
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

        const distance = 24 - getProgress(player, move.from);

        if (move.die < distance) return false;

        if (move.die === distance) return true;

        // При снятии с перебором нельзя пропускать
        // шашки, находящиеся дальше от выхода.
        for (let point = 1; point <= 24; point++) {
            if (
                game.board[point - 1][player] > 0 &&
                isInHome(player, point) &&
                getProgress(player, point) < getProgress(player, move.from)
            ) {
                return false;
            }
        }

        return true;
    }

    function showMessage(message) {
        const element = document.getElementById("game-message");

        if (element) {
            element.textContent = message || "";
        }
    }

    // Запуск анимации костей.
    function animateDice() {
        const diceDisplay = document.getElementById("dice-display");

        if (!diceDisplay) return;

        diceDisplay.classList.remove("dice-rolling");

        // Принудительный перезапуск CSS-анимации.
        void diceDisplay.offsetWidth;

        diceDisplay.classList.add("dice-rolling");
    }

    // Остановка анимации костей.
    function stopDiceAnimation() {
        const diceDisplay = document.getElementById("dice-display");

        if (!diceDisplay) return;

        diceDisplay.classList.remove("dice-rolling");
    }

    function updateControls() {
        const game = getGame();

        if (!game || !currentState) {
            if (rollButton) rollButton.disabled = true;
            if (finishButton) finishButton.disabled = true;
            return;
        }

        const myTurn =
            game.status === "playing" &&
            game.turn === currentState.player;
        const bothConnected =
    socket.connected &&
    Boolean(
        currentState.players?.white &&
        currentState.players?.black
    );

        const dice = game.dice || [];
        const moves = getLegalMoves();

        if (rollButton) {
    rollButton.disabled =
        !myTurn ||
        !bothConnected ||
        dice.length > 0 ||
        pendingAction;
}

        if (finishButton) {
    finishButton.disabled =
        !myTurn ||
        !bothConnected ||
        dice.length === 0 ||
        moves.length > 0 ||
        pendingAction;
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

            addDynamic(object) {
                this.dynamicObjects.push(object);
                return object;
            }

            clearDynamicObjects() {
                for (const object of this.dynamicObjects) {
                    if (object && object.active) {
                        object.destroy();
                    }
                }

                this.dynamicObjects = [];
            }

            drawBoard() {
                const graphics = this.add.graphics();

                // Многослойная деревянная рама.
                graphics.fillStyle(0x080b09, 0.45);
                graphics.fillRoundedRect(14, 18, 1172, 650, 22);

                graphics.fillStyle(0x241309);
                graphics.fillRoundedRect(18, 12, 1164, 650, 20);

                graphics.fillStyle(0x59351f);
                graphics.fillRoundedRect(25, 19, 1150, 636, 16);

                graphics.fillStyle(0x93633b);
                graphics.fillRoundedRect(31, 25, 1138, 624, 13);

                graphics.fillStyle(0x3b2417);
                graphics.fillRoundedRect(38, 32, 1124, 610, 10);

                // Золотистые линии по краю.
                graphics.lineStyle(2, 0xd5ad70, 0.85);
                graphics.strokeRoundedRect(29, 23, 1142, 628, 13);

                graphics.lineStyle(1, 0xe2c18e, 0.35);
                graphics.strokeRoundedRect(42, 36, 1116, 602, 7);

                // Игровое сукно.
                graphics.fillStyle(0x102b23);
                graphics.fillRect(48, 42, 1104, 596);

                graphics.fillStyle(0x174236);
                graphics.fillRect(53, 47, 1094, 586);

                graphics.lineStyle(1, 0x7ca18a, 0.045);

                for (let y = 55; y < 630; y += 9) {
                    graphics.lineBetween(55, y, 1145, y);
                }

                // Центральная деревянная планка.
                graphics.fillStyle(0x24150d);
                graphics.fillRect(548, 42, 104, 596);

                graphics.fillStyle(0x694329);
                graphics.fillRect(557, 47, 86, 586);

                graphics.fillStyle(0x3d2719);
                graphics.fillRect(565, 47, 70, 586);

                graphics.lineStyle(2, 0xc49a61, 0.65);
                graphics.lineBetween(557, 48, 557, 632);
                graphics.lineBetween(643, 48, 643, 632);

                for (let point = 1; point <= 24; point++) {
                    this.drawPoint(graphics, point);
                }

                this.add.text(600, 340, "LONG NARDI", {
                    fontFamily: "Georgia",
                    fontSize: "13px",
                    color: "#d9b477",
                    fontStyle: "bold",
                    letterSpacing: 3
                }).setOrigin(0.5);

                // Латунные крепления.
                const rivets = [
                    [43, 40], [1157, 40],
                    [43, 630], [1157, 630]
                ];

                for (const [x, y] of rivets) {
                    graphics.fillStyle(0x1b1009);
                    graphics.fillCircle(x, y, 5);

                    graphics.fillStyle(0xd2ad76);
                    graphics.fillCircle(x, y, 3);

                    graphics.fillStyle(0xffe3ad, 0.7);
                    graphics.fillCircle(x - 1, y - 1, 1);
                }
            }

            drawPoint(graphics, point) {
                const pos = pointPosition(point);

                const half = 27;
                const baseY = pos.side === "top" ? 48 : 632;
                const tipY = pos.side === "top" ? 322 : 358;

                const color =
                    point % 2 === 0
                        ? 0x9a6040
                        : 0xe0c18c;

                // Тень треугольника.
                graphics.fillStyle(0x000000, 0.16);
                graphics.beginPath();
                graphics.moveTo(pos.x - half + 2, baseY + 2);
                graphics.lineTo(pos.x + half + 2, baseY + 2);
                graphics.lineTo(pos.x + 2, tipY + 2);
                graphics.closePath();
                graphics.fillPath();

                // Основной треугольник.
                graphics.fillStyle(color, 0.98);
                graphics.beginPath();
                graphics.moveTo(pos.x - half, baseY);
                graphics.lineTo(pos.x + half, baseY);
                graphics.lineTo(pos.x, tipY);
                graphics.closePath();
                graphics.fillPath();

                // Светлая грань.
                graphics.lineStyle(1, 0xffe1ad, 0.35);
                graphics.beginPath();
                graphics.moveTo(pos.x - half + 2, baseY + 1);
                graphics.lineTo(pos.x, tipY - 2);
                graphics.strokePath();

                // Тёмная грань.
                graphics.lineStyle(1, 0x21150e, 0.45);
                graphics.beginPath();
                graphics.moveTo(pos.x, tipY);
                graphics.lineTo(pos.x + half, baseY);
                graphics.strokePath();

                const numberY =
                    pos.side === "top" ? 25 : 651;

                this.add.text(pos.x, numberY, String(point), {
                    fontFamily: "Georgia",
                    fontSize: "12px",
                    color: "#ead7b4",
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

                const game = getGame();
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

                if (pendingAction) return;

                const moves = getLegalMoves();
                const ownCount = game.board[point - 1][player];

                if (selectedPoint === null) {
                    if (ownCount > 0) {
                        this.selectPoint(point, moves);
                    } else {
                        showMessage("Выбери свою шашку.");
                    }

                    return;
                }

                if (selectedPoint === point) {
                    selectedPoint = null;
                    this.renderState(currentState);
                    showMessage("");
                    return;
                }

                const matchingMove = moves.find(move => {
                    return (
                        move.from === selectedPoint &&
                        !isBearingOff(game, player, move) &&
                        getDestination(move.from, move.die) === point
                    );
                });

                if (matchingMove) {
                    this.sendMove(matchingMove);
                    return;
                }

                if (ownCount > 0) {
                    this.selectPoint(point, moves);
                    return;
                }

                showMessage("Этот ход запрещён правилами.");
            }

            selectPoint(point, moves) {
                const available = moves.filter(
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
                if (!currentState || pendingAction) return;

                const game = getGame();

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
                if (pendingAction) return;

                pendingAction = true;
                selectedPoint = null;

                socket.emit("move_checker", {
                    from: move.from,
                    die: move.die
                });

                this.renderState(currentState);
                updateControls();

                showMessage("Отправляем ход...");
            }

            drawChecker(position, y, color, selected) {
                const g = this.add.graphics();

                const isWhite = color === "white";

                const fill = isWhite ? 0xf0dfbb : 0x292e30;
                const edge = isWhite ? 0x987b50 : 0x101415;
                const highlight = isWhite ? 0xfff4dc : 0x596061;

                // Мягкая тень.
                g.fillStyle(0x000000, 0.34);
                g.fillEllipse(position.x + 3, y + 7, 45, 17);

                // Нижний ободок.
                g.fillStyle(edge);
                g.fillCircle(position.x, y + 2, 22);

                // Основная поверхность.
                g.fillStyle(fill);
                g.fillCircle(position.x, y, 21);

                // Внешний кант.
                g.lineStyle(
                    1.5,
                    isWhite ? 0xffe6b8 : 0x929999,
                    0.95
                );
                g.strokeCircle(position.x, y, 21);

                // Внутренний ободок.
                g.lineStyle(
                    2,
                    isWhite ? 0xb69a6b : 0x555d5e,
                    0.9
                );
                g.strokeCircle(position.x, y, 17);

                // Объёмная поверхность.
                g.fillStyle(highlight, 0.24);
                g.fillEllipse(position.x - 3, y - 5, 29, 21);

                // Центральный круг.
                g.lineStyle(
                    1,
                    isWhite ? 0xc3a77a : 0x737b7c,
                    0.55
                );
                g.strokeCircle(position.x, y, 11);

                // Отражение света.
                g.fillStyle(0xffffff, isWhite ? 0.48 : 0.2);
                g.fillEllipse(position.x - 7, y - 10, 10, 4);

                g.fillStyle(0xffffff, 0.12);
                g.fillCircle(position.x + 6, y + 5, 3);

                // Подсветка выбранной шашки.
                if (selected) {
                    g.lineStyle(3, C.selected, 1);
                    g.strokeCircle(position.x, y, 26);

                    g.fillStyle(C.selected, 0.12);
                    g.fillCircle(position.x, y, 29);
                }

                this.addDynamic(g);

                if (selected) {
                    this.tweens.add({
                        targets: g,
                        alpha: { from: 0.72, to: 1 },
                        duration: 700,
                        yoyo: true,
                        repeat: -1
                    });
                }
            }

            drawCheckerStack(position, count, color, selected) {
                if (!count) return;

                const visible = Math.min(count, 12);
                const spacing = 18;

                for (let i = 0; i < visible; i++) {
                    const y =
                        position.side === "top"
                            ? 78 + i * spacing
                            : 602 - i * spacing;

                    this.drawChecker(
                        position,
                        y,
                        color,
                        selected && i === 0
                    );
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

                    label.setDepth(10);
                    this.addDynamic(label);
                }
            }

            drawLegalHints(game, player) {
                if (
                    game.status !== "playing" ||
                    game.turn !== player
                ) {
                    return;
                }

                const moves = getLegalMoves();
                const g = this.add.graphics();

                if (selectedPoint !== null) {
                    const selectedMoves = moves.filter(
                        move => move.from === selectedPoint
                    );

                    for (const move of selectedMoves) {
                        if (isBearingOff(game, player, move)) {
                            const y =
                                player === "white" ? 145 : 535;

                            g.lineStyle(4, C.legal, 0.95);
                            g.strokeRoundedRect(
                                558, y - 32, 84, 64, 10
                            );

                            g.fillStyle(C.legal, 0.12);
                            g.fillRoundedRect(
                                558, y - 32, 84, 64, 10
                            );

                            continue;
                        }

                        const destination = getDestination(
                            move.from,
                            move.die
                        );

                        const pos = pointPosition(destination);
                        const hintY =
                            pos.side === "top" ? 185 : 495;

                        g.fillStyle(C.legal, 0.12);
                        g.fillCircle(pos.x, hintY, 27);

                        g.lineStyle(3, C.legal, 1);
                        g.strokeCircle(pos.x, hintY, 24);

                        g.fillStyle(C.legal, 0.95);
                        g.fillCircle(pos.x, hintY, 5);
                    }
                } else {
                    for (const move of moves) {
                        const pos = pointPosition(move.from);
                        const hintY =
                            pos.side === "top" ? 185 : 495;

                        g.lineStyle(2, C.gold, 0.85);
                        g.strokeCircle(pos.x, hintY, 24);

                        g.fillStyle(C.gold, 0.12);
                        g.fillCircle(pos.x, hintY, 27);
                    }
                }

                this.addDynamic(g);
            }

            drawOffCounters(game) {
                const whiteOff = game.off.white || 0;
                const blackOff = game.off.black || 0;

                const whiteText = this.add.text(
                    600, 82, "СНЯТО: " + whiteOff,
                    {
                        fontFamily: "Arial",
                        fontSize: "11px",
                        color: "#f2e5ca",
                        fontStyle: "bold"
                    }
                ).setOrigin(0.5);

                const blackText = this.add.text(
                    600, 598, "СНЯТО: " + blackOff,
                    {
                        fontFamily: "Arial",
                        fontSize: "11px",
                        color: "#f2e5ca",
                        fontStyle: "bold"
                    }
                ).setOrigin(0.5);

                this.addDynamic(whiteText);
                this.addDynamic(blackText);

                const activeY =
                    game.turn === "white" ? 145 : 535;

                const activeColor =
                    game.turn === "white" ? C.cream : C.black;

                const tray = this.add.graphics();

                tray.fillStyle(0x000000, 0.3);
                tray.fillRoundedRect(
                    565, activeY - 28, 70, 56, 8
                );

                tray.lineStyle(2, C.gold, 0.75);
                tray.strokeRoundedRect(
                    565, activeY - 28, 70, 56, 8
                );

                tray.fillStyle(activeColor, 0.95);
                tray.fillCircle(600, activeY, 15);

                tray.lineStyle(2, C.gold, 0.8);
                tray.strokeCircle(600, activeY, 15);

                this.addDynamic(tray);
            }

            renderState(data) {
                if (!data || !data.game) return;

                const previousTurnKey = lastTurnKey;
                currentState = data;

                const game = data.game;
                const player = data.player;

                const newTurnKey =
                    `${game.turn}:${(game.dice || []).join(",")}`;

                if (
                    previousTurnKey !== null &&
                    previousTurnKey !== newTurnKey
                ) {
                    selectedPoint = null;
                }

                lastTurnKey = newTurnKey;
                pendingAction = false;

                this.clearDynamicObjects();

                if (
                    selectedPoint !== null &&
                    (
                        !game.board[selectedPoint - 1] ||
                        game.board[selectedPoint - 1][player] <= 0
                    )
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
                        point === selectedPoint &&
                        player === "white"
                    );

                    this.drawCheckerStack(
                        position,
                        stack.black,
                        "black",
                        point === selectedPoint &&
                        player === "black"
                    );
                }

                this.drawOffCounters(game);
                updateControls();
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

    // Получение обновлённого состояния игры.
    socket.on("game_state", data => {
        stopDiceAnimation();

        updateBoard(data);

        if (data.game?.status === "finished") {
            selectedPoint = null;
            pendingAction = false;
        }
    });

    socket.on("game_created", () => {
        stopDiceAnimation();
        selectedPoint = null;
        pendingAction = false;
        createGame();
    });

    socket.on("game_joined", () => {
        stopDiceAnimation();
        selectedPoint = null;
        pendingAction = false;
        createGame();
    });

    socket.on("game_rejoined", () => {
        stopDiceAnimation();
        selectedPoint = null;
        pendingAction = false;
        createGame();
    });

    // Обработка ошибок сервера.
    socket.on("game_error", data => {
        stopDiceAnimation();

        pendingAction = false;

        showMessage(data?.message || "Ошибка игры.");
        updateControls();

        if (boardScene && currentState) {
            boardScene.renderState(currentState);
        }
    });

    socket.on("opponent_disconnected", () => {
        stopDiceAnimation();
        showMessage("Соперник отключился.");
    });
    socket.on("session_replaced", data => {
    pendingAction = true;
    selectedPoint = null;
    stopDiceAnimation();
    updateControls();

    showMessage(
        data?.message ||
        "Игра открыта в другом окне. Обнови страницу для продолжения."
    );
});

    // Бросок костей.
    if (rollButton) {
        rollButton.addEventListener("click", () => {
            const game = getGame();

            if (
                !game ||
                game.status !== "playing" ||
                game.turn !== currentState?.player ||
                (game.dice || []).length > 0 ||
                pendingAction
            ) {
                return;
            }

            selectedPoint = null;
            pendingAction = true;

            animateDice();

            socket.emit("roll_dice");

            updateControls();
            showMessage("Бросаем кости...");
        });
    }

    // Завершение хода.
    if (finishButton) {
        finishButton.addEventListener("click", () => {
            const game = getGame();

            if (
                !game ||
                game.status !== "playing" ||
                game.turn !== currentState?.player ||
                !(game.dice || []).length ||
                getLegalMoves().length > 0 ||
                pendingAction
            ) {
                return;
            }

            selectedPoint = null;
            pendingAction = true;

            socket.emit("finish_turn");

            updateControls();
            showMessage("Передаём ход сопернику...");
        });
    }

    const backButton = document.getElementById("back-to-menu");

    if (backButton) {
        backButton.addEventListener("click", () => {
            stopDiceAnimation();
            selectedPoint = null;
        });
    }

    updateControls();
})();
