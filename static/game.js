
(() => {
    "use strict";

    const socket = window.nardiSocket;

    if (!socket || typeof Phaser === "undefined") {
        console.error("Не загружен Socket.IO или Phaser.");
        return;
    }

    const WIDTH = 1200;
    const HEIGHT = 675;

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
    let preferredNextPoint = null;
    let pendingAnimationMoves = null;
    let currentState = null;
    let gameStarted = false;
    let pendingAction = false;
    let lastTurnKey = null;
    let actionTimeout = null;
    let disconnected = false;
    let sessionReplaced = false;
    let boardDiceRollRequested = false;

    const container = document.getElementById("board-container");
    const rollButton = document.getElementById("roll-dice");
    const finishButton = document.getElementById("finish-turn");

    if (!container) {
        console.error("Не найден board-container.");
        return;
    }

    container.style.width = "100%";
    container.style.aspectRatio = "1200 / 675";

    function pointPosition(point) {
        // White head 24: top-right. Black head 12: bottom-left.
        if (point >= 1 && point <= 6) {
            return { x: 1020 - (point - 1) * 70, y: 612, side: "bottom" };
        }
        if (point >= 7 && point <= 12) {
            return { x: 530 - (point - 7) * 70, y: 612, side: "bottom" };
        }
        if (point >= 13 && point <= 18) {
            return { x: 180 + (point - 13) * 70, y: 38, side: "top" };
        }
        return { x: 670 + (point - 19) * 70, y: 38, side: "top" };
    }

    function getGame() {
        return currentState?.game || null;
    }

    function getLegalMoves() {
        if (!currentState) return [];
        const moves = currentState.game?.legal_moves ?? currentState.legal_moves;
        return Array.isArray(moves) ? moves : [];
    }

    function getLegalRoutes() {
        const routes = currentState?.legal_routes;
        return Array.isArray(routes) ? routes : [];
    }

    function showMessage(message) {
        const element = document.getElementById("game-message");

        if (element) {
            element.textContent = message || "";
        }
    }

    function animateDice() {
        const diceDisplay = document.getElementById("dice-display");

        if (!diceDisplay) return;

        diceDisplay.classList.remove("dice-rolling");
        void diceDisplay.offsetWidth;
        diceDisplay.classList.add("dice-rolling");
    }

    function stopDiceAnimation() {
        const diceDisplay = document.getElementById("dice-display");

        if (diceDisplay) {
            diceDisplay.classList.remove("dice-rolling");
        }
    }

    function clearActionTimeout() {
        if (actionTimeout !== null) {
            clearTimeout(actionTimeout);
            actionTimeout = null;
        }
    }

    function beginPendingAction(message) {
        if (
            pendingAction ||
            disconnected ||
            sessionReplaced ||
            !socket.connected
        ) {
            return false;
        }

        pendingAction = true;

        clearActionTimeout();

        actionTimeout = setTimeout(() => {
            actionTimeout = null;

            if (!pendingAction || disconnected || sessionReplaced) {
                return;
            }

            // Не разблокируем действие автоматически:
            // сервер мог обработать запрос, а ответ мог задержаться.
            showMessage(
                "Ответ сервера задерживается. Не повторяй действие. " +
                "Обнови страницу, чтобы восстановить состояние партии."
            );

            updateControls();
        }, 12000);

        if (message) {
            showMessage(message);
        }

        updateControls();

        return true;
    }

    function finishPendingAction() {
        pendingAction = false;
        clearActionTimeout();
        updateControls();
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
            !disconnected &&
            !sessionReplaced &&
            Boolean(
                currentState.players?.white &&
                currentState.players?.black
            );

        const dice = game.dice || [];
        const usedDice = game.used_dice || [];
        const hasRolled = dice.length > 0 || usedDice.length > 0;
        const moves = getLegalMoves();

        if (rollButton) {
            rollButton.textContent = hasRolled
                ? "Кости уже брошены"
                : (myTurn
                    ? "Бросить кости"
                    : (currentState.bot ? "Ход бота..." : "Ход соперника"));

            rollButton.disabled =
                !myTurn ||
                !bothConnected ||
                hasRolled ||
                pendingAction;
        }

        if (finishButton) {
            finishButton.disabled =
                !myTurn ||
                !bothConnected ||
                !hasRolled ||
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
                this.lastRenderedGame = null;
            }

            preload() {
                this.load.image("board-art", "/static/board.svg");
                this.load.svg("checker-white", "/static/checker-white.svg", {
                    width: 128,
                    height: 128
                });
                this.load.svg("checker-black", "/static/checker-black.svg", {
                    width: 128,
                    height: 128
                });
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
                const board = this.add.image(WIDTH / 2, HEIGHT / 2, "board-art");
                board.setDisplaySize(WIDTH, HEIGHT);
                board.setDepth(-20);

                for (let point = 1; point <= 24; point++) {
                    const pos = pointPosition(point);
                    const labelY = pos.side === "top" ? 22 : 651;
                    const plate = this.add.graphics();
                    plate.fillStyle(0x4b2818, 0.98);
                    plate.fillRoundedRect(pos.x - 12, labelY - 8, 24, 16, 3);
                    plate.lineStyle(1, 0xd0a66a, 0.65);
                    plate.strokeRoundedRect(pos.x - 12, labelY - 8, 24, 16, 3);
                    plate.setDepth(3);

                    this.add.text(pos.x, labelY, String(point), {
                        fontFamily: "Georgia",
                        fontSize: "10px",
                        color: "#f0d7a8",
                        fontStyle: "bold"
                    }).setOrigin(0.5).setDepth(4);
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

                graphics.fillStyle(0x000000, 0.16);
                graphics.beginPath();
                graphics.moveTo(pos.x - half + 2, baseY + 2);
                graphics.lineTo(pos.x + half + 2, baseY + 2);
                graphics.lineTo(pos.x + 2, tipY + 2);
                graphics.closePath();
                graphics.fillPath();

                graphics.fillStyle(color, 0.98);
                graphics.beginPath();
                graphics.moveTo(pos.x - half, baseY);
                graphics.lineTo(pos.x + half, baseY);
                graphics.lineTo(pos.x, tipY);
                graphics.closePath();
                graphics.fillPath();

                graphics.lineStyle(1, 0xffe1ad, 0.35);
                graphics.beginPath();
                graphics.moveTo(pos.x - half + 2, baseY + 1);
                graphics.lineTo(pos.x, tipY - 2);
                graphics.strokePath();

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
                            -32, -155, 64, 310
                        ),
                        Phaser.Geom.Rectangle.Contains
                    );
                    // Blank-point hit area stays behind visible checker sprites.
                    zone.setDepth(5);
                    zone.input.cursor = "pointer";

                    zone.on("pointerdown", () => {
                        this.handlePointClick(point);
                    });
                }
            }

            createOffZones() {
                const whiteZone = this.add.zone(1100, 515, 90, 120);
                whiteZone.setInteractive();

                whiteZone.on("pointerdown", () => {
                    this.handleBearOffClick("white");
                });

                const blackZone = this.add.zone(100, 160, 90, 120);
                blackZone.setInteractive();

                blackZone.on("pointerdown", () => {
                    this.handleBearOffClick("black");
                });
            }

            handlePointClick(point) {
                if (!currentState || pendingAction || disconnected) {
                    return;
                }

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

                const moves = getLegalRoutes();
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
                    preferredNextPoint = null;
                    this.renderState(currentState);
                    showMessage("");
                    return;
                }

                const matchingRoutes = moves
                    .filter(route =>
                        route.from === selectedPoint &&
                        route.to === point &&
                        route.bear_off === false
                    )
                    .sort((a, b) => b.moves.length - a.moves.length);

                if (matchingRoutes.length) {
                    this.sendMoveSequence(matchingRoutes[0]);
                    return;
                }

                if (ownCount > 0) {
                    this.selectPoint(point, moves);
                    return;
                }

                showMessage("Этот ход запрещён правилами.");
            }

            selectPoint(point, routes) {
                const available = routes.filter(
                    route => route.from === point
                );

                if (!available.length) {
                    showMessage("С этой шашки сейчас нельзя ходить.");
                    return;
                }

                selectedPoint = point;
                this.renderState(currentState);

                showMessage("Выбери конечный пункт маршрута — можно пройти обе кости одной шашкой.");
            }

            handleBearOffClick(player) {
                if (
                    !currentState ||
                    pendingAction ||
                    disconnected
                ) {
                    return;
                }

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

                const route = getLegalRoutes()
                    .filter(candidate =>
                        candidate.from === selectedPoint &&
                        candidate.bear_off === true
                    )
                    .sort((a, b) => b.moves.length - a.moves.length)[0];

                if (!route) {
                    showMessage("Эту шашку пока нельзя снять.");
                    return;
                }

                this.sendMoveSequence(route);
            }

            sendMoveSequence(route) {
                if (!beginPendingAction("Выполняем ход: " + route.dice.join(" + ") + "...")) {
                    return;
                }

                selectedPoint = null;
                // If the player chose only the first die of a multi-step route,
                // keep that checker selected when it can legally continue.
                preferredNextPoint =
                    route.moves.length === 1 &&
                    !route.moves[0].bear_off &&
                    Number.isInteger(route.moves[0].to)
                        ? route.moves[0].to
                        : null;
                this.renderState(currentState);
                pendingAnimationMoves = route.moves;

                socket.emit("move_sequence", {
                    moves: route.moves.map(move => ({
                        from: move.from,
                        die: move.die
                    }))
                });

                updateControls();
            }

            drawChecker(position, y, color, selected, point = null) {
                const texture = color === "white"
                    ? "checker-white"
                    : "checker-black";

                const checker = this.add.image(position.x, y, texture);
                checker.setDisplaySize(44, 44);
                checker.setDepth(10);
                // Enlarge the click target without reaching the neighboring point.
                // All checkers in a stack share the same destination point.
                // SVG source is 128x128; Phaser hit areas use texture-local coordinates.
                // The checker is displayed at 44x44, so radius 84 maps to ~29 screen pixels.
                checker.setInteractive(
                    new Phaser.Geom.Circle(64, 64, 84),
                    Phaser.Geom.Circle.Contains
                );
                checker.input.cursor = "pointer";
                if (Number.isInteger(point)) {
                    checker.on("pointerdown", () => this.handlePointClick(point));
                }
                this.addDynamic(checker);

                if (selected) {
                    const ring = this.add.graphics();
                    ring.lineStyle(3, C.selected, 1);
                    ring.strokeCircle(position.x, y, 27);
                    ring.fillStyle(C.selected, 0.1);
                    ring.fillCircle(position.x, y, 30);
                    ring.setDepth(11);
                    this.addDynamic(ring);

                    this.tweens.add({
                        targets: ring,
                        alpha: { from: 0.62, to: 1 },
                        duration: 720,
                        yoyo: true,
                        repeat: -1
                    });
                }

                return checker;
            }

            drawCheckerStack(position, count, color, selected, point) {
                if (!count) return;

                const visible = Math.min(count, 15);
                // Fit all 15 checkers inside each triangular point.
                const spacing = 13.5;

                for (let i = 0; i < visible; i++) {
                    const y =
                        position.side === "top"
                            ? 68 + i * spacing
                            : 607 - i * spacing;

                    this.drawChecker(
                        position,
                        y,
                        color,
                        selected && i === visible - 1,
                        point
                    );
                }

                if (count > 1) {
                    const y =
                        position.side === "top"
                            ? 68 + (visible - 1) * spacing
                            : 607 - (visible - 1) * spacing;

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

            animateCheckerMove(previousGame, game) {
                if (!previousGame || !previousGame.board || !game.board) return;

                for (const color of ["white", "black"]) {
                    let sourcePoint = null;
                    let destinationPoint = null;

                    for (let index = 0; index < 24; index++) {
                        const before = previousGame.board[index][color] || 0;
                        const after = game.board[index][color] || 0;
                        if (before - after === 1) sourcePoint = index + 1;
                        if (after - before === 1) destinationPoint = index + 1;
                    }

                    const wasTakenOff =
                        (game.off?.[color] || 0) === (previousGame.off?.[color] || 0) + 1;

                    if (!sourcePoint || (!destinationPoint && !wasTakenOff)) continue;

                    const sourcePosition = pointPosition(sourcePoint);
                    const oldCount = previousGame.board[sourcePoint - 1][color] || 1;
                    const sourceY = sourcePosition.side === "top"
                        ? 68 + (oldCount - 1) * 13.5
                        : 607 - (oldCount - 1) * 13.5;

                    let targetPosition;
                    let targetY;
                    if (destinationPoint) {
                        targetPosition = pointPosition(destinationPoint);
                        const newCount = game.board[destinationPoint - 1][color] || 1;
                        targetY = targetPosition.side === "top"
                            ? 68 + (newCount - 1) * 13.5
                            : 607 - (newCount - 1) * 13.5;
                    } else {
                        targetPosition = {
                            x: color === "white" ? 1100 : 100,
                            side: color === "white" ? "bottom" : "top"
                        };
                        targetY = color === "white" ? 515 : 160;
                    }

                    const ghost = this.drawChecker(
                        sourcePosition, sourceY, color, false
                    );
                    ghost.setDepth(30);
                    this.tweens.add({
                        targets: ghost,
                        x: targetPosition.x,
                        y: targetY,
                        duration: 850,
                        ease: "Cubic.easeInOut",
                        onComplete: () => ghost.destroy()
                    });
                    break;
                }
            }

            animateCheckerSequence(previousGame, game, moves) {
                if (!previousGame?.board || !moves?.length) return;

                const color = currentState?.player;
                const startPoint = moves[0].from;
                const startPosition = pointPosition(startPoint);
                const startCount = previousGame.board[startPoint - 1][color] || 1;
                const startY = startPosition.side === "top"
                    ? 68 + (startCount - 1) * 13.5
                    : 607 - (startCount - 1) * 13.5;

                const ghost = this.drawChecker(startPosition, startY, color, false);
                ghost.setDepth(60);

                const targets = [];
                let simulated = previousGame;
                for (const move of moves) {
                    if (move.bear_off || move.to === null) {
                        targets.push({
                            x: color === "white" ? 1100 : 100,
                            y: color === "white" ? 515 : 160
                        });
                        break;
                    }

                    const position = pointPosition(move.to);
                    const count = simulated.board[move.to - 1][color] || 0;
                    const y = position.side === "top"
                        ? 68 + count * 13.5
                        : 607 - count * 13.5;
                    targets.push({ x: position.x, y });

                    simulated = {
                        ...simulated,
                        board: simulated.board.map((point, index) => ({
                            ...point,
                            [color]: (point[color] || 0)
                                - (index === move.from - 1 ? 1 : 0)
                                + (index === move.to - 1 ? 1 : 0)
                        }))
                    };
                }

                const fly = index => {
                    if (index >= targets.length || !ghost.active) {
                        if (ghost.active) ghost.destroy();
                        if (currentState && boardScene === this) {
                            this.renderState(currentState);
                        }
                        return;
                    }
                    this.tweens.add({
                        targets: ghost,
                        x: targets[index].x,
                        y: targets[index].y,
                        duration: 520,
                        ease: "Cubic.easeInOut",
                        onComplete: () => fly(index + 1)
                    });
                };
                fly(0);
            }

            drawLegalHints(game, player) {
                if (
                    game.status !== "playing" ||
                    game.turn !== player
                ) {
                    return;
                }

                const moves = getLegalRoutes();
                const g = this.add.graphics();

                if (selectedPoint !== null) {
                    const selectedMoves = moves.filter(
                        route => route.from === selectedPoint
                    );

                    for (const move of selectedMoves) {
                        if (move.bear_off === true) {
                            const x = player === "white" ? 1100 : 100;
                            const y = player === "white" ? 515 : 160;

                            g.lineStyle(4, C.legal, 0.95);
                            g.strokeRoundedRect(
                                x - 42, y - 55, 84, 110, 10
                            );

                            g.fillStyle(C.legal, 0.12);
                            g.fillRoundedRect(
                                x - 42, y - 55, 84, 110, 10
                            );

                            continue;
                        }

                        if (
                            typeof move.to !== "number" ||
                            move.to < 1 ||
                            move.to > 24
                        ) {
                            continue;
                        }

                        const pos = pointPosition(move.to);
                        const targetCount = game.board[move.to - 1][player] || 0;
                        const visible = Math.min(targetCount, 15);
                        // Подсветка показывает именно место, куда ляжет новая шашка.
                        const hintY = pos.side === "top"
                            ? 68 + visible * 13.5
                            : 607 - visible * 13.5;

                        g.fillStyle(C.legal, 0.16);
                        g.fillCircle(pos.x, hintY, 28);

                        g.lineStyle(3, C.legal, 1);
                        g.strokeCircle(pos.x, hintY, 25);

                        g.fillStyle(C.legal, 0.95);
                        g.fillCircle(pos.x, hintY, 5);

                        const dieLabel = this.add.text(
                            pos.x,
                            hintY - 38,
                            move.dice.join("+"),
                            {
                                fontFamily: "Arial",
                                fontSize: "16px",
                                fontStyle: "bold",
                                color: "#10251c",
                                backgroundColor: "#73e2ad",
                                padding: { left: 5, right: 5, top: 2, bottom: 2 }
                            }
                        ).setOrigin(0.5).setDepth(21);
                        this.addDynamic(dieLabel);
                    }
                } else {
                    for (const move of moves) {
                        const pos = pointPosition(move.from);
                        const count = game.board[move.from - 1][player] || 1;
                        const visible = Math.min(count, 15);
                        const hintY = pos.side === "top"
                            ? 68 + (visible - 1) * 13.5
                            : 607 - (visible - 1) * 13.5;

                        g.lineStyle(3, C.gold, 0.95);
                        g.strokeCircle(pos.x, hintY, 27);

                        g.fillStyle(C.gold, 0.18);
                        g.fillCircle(pos.x, hintY, 30);
                    }
                }

                g.setDepth(20);
                this.addDynamic(g);
            }

            drawBoardDice(game) {
                const remaining = Array.isArray(game.dice) ? game.dice : [];
                const used = Array.isArray(game.used_dice) ? game.used_dice : [];
                const values = [...remaining, ...used];
                const centerX = 600;
                const centerY = 339;

                const title = this.add.text(centerX, 289, "БРОСОК КОСТЕЙ", {
                    fontFamily: "Arial",
                    fontSize: "11px",
                    color: "#e5c58e",
                    fontStyle: "bold",
                    letterSpacing: 2,
                    stroke: "#24150e",
                    strokeThickness: 3
                }).setOrigin(0.5).setDepth(25);
                this.addDynamic(title);

                if (!values.length) {
                    const waiting = this.add.text(centerX, centerY, "БРОСЬТЕ", {
                        fontFamily: "Arial",
                        fontSize: "10px",
                        color: "#d7bd91",
                        fontStyle: "bold",
                        letterSpacing: 1,
                        align: "center",
                        stroke: "#24150e",
                        strokeThickness: 3
                    }).setOrigin(0.5).setDepth(25);
                    this.addDynamic(waiting);
                    return [];
                }

                // The center bar is narrow: regular dice sit vertically,
                // while doubles use a compact two-by-two arrangement.
                const isDoubleRoll = values.length > 2;
                const size = isDoubleRoll ? 25 : 38;
                const positions = isDoubleRoll
                    ? values.map((_, index) => ({
                        x: centerX + (index % 2 ? 14 : -14),
                        y: centerY - 14 + Math.floor(index / 2) * 28
                    }))
                    : values.map((_, index) => ({
                        x: centerX,
                        y: centerY + (index === 0 ? -23 : 23)
                    }));

                const diceObjects = [];
                values.forEach((value, index) => {
                    const { x, y } = positions[index];
                    const isUsed = index >= remaining.length;
                    const alpha = isUsed ? 0.42 : 1;
                    const half = size / 2;
                    const die = this.add.container(x, y).setDepth(26);
                    const face = this.add.graphics();

                    face.fillStyle(0x000000, 0.5 * alpha);
                    face.fillRoundedRect(-half + 4, -half + 7, size, size, 8);
                    face.fillStyle(0x725333, alpha);
                    face.fillRoundedRect(-half + 2, -half + 4, size, size, 8);
                    face.fillStyle(0xe4d1ad, alpha);
                    face.fillRoundedRect(-half, -half + 2, size, size, 8);
                    face.fillStyle(0xfff8e8, alpha);
                    face.fillRoundedRect(-half, -half - 2, size - 2, size - 2, 8);
                    face.lineStyle(1.5, 0xb99b6d, alpha);
                    face.strokeRoundedRect(-half, -half - 2, size - 2, size - 2, 8);
                    face.lineStyle(1, 0xffffff, 0.62 * alpha);
                    face.beginPath();
                    face.moveTo(-half + 7, -half + 3);
                    face.lineTo(half - 10, -half + 3);
                    face.strokePath();

                    const p = size * 0.25;
                    const pip = Math.max(2.4, size * 0.075);
                    const dots = {
                        1: [[0, 0]],
                        2: [[-p, -p], [p, p]],
                        3: [[-p, -p], [0, 0], [p, p]],
                        4: [[-p, -p], [p, -p], [-p, p], [p, p]],
                        5: [[-p, -p], [p, -p], [0, 0], [-p, p], [p, p]],
                        6: [[-p, -p], [p, -p], [-p, 0], [p, 0], [-p, p], [p, p]]
                    }[value] || [];

                    for (const [dx, dy] of dots) {
                        face.fillStyle(0x2d2117, alpha);
                        face.fillCircle(dx + 0.8, dy + 1, pip + 0.7);
                        face.fillStyle(0x332315, alpha);
                        face.fillCircle(dx, dy, pip);
                    }

                    die.add(face);
                    this.addDynamic(die);
                    diceObjects.push(die);
                });

                return diceObjects;
            }

            drawOffCounters(game) {
                const whiteOff = game.off.white || 0;
                const blackOff = game.off.black || 0;

                const whitePlate = this.add.graphics();
                whitePlate.fillStyle(0x4b2818, 0.96);
                whitePlate.fillRoundedRect(1055, 472, 90, 56, 6);
                whitePlate.lineStyle(1, 0xd0a66a, 0.55);
                whitePlate.strokeRoundedRect(1055, 472, 90, 56, 6);
                this.addDynamic(whitePlate);

                const blackPlate = this.add.graphics();
                blackPlate.fillStyle(0x4b2818, 0.96);
                blackPlate.fillRoundedRect(55, 117, 90, 56, 6);
                blackPlate.lineStyle(1, 0xd0a66a, 0.55);
                blackPlate.strokeRoundedRect(55, 117, 90, 56, 6);
                this.addDynamic(blackPlate);

                const whiteText = this.add.text(1100, 500, "БЕЛЫЕ\n" + whiteOff + " / 15", {
                    fontFamily: "Arial",
                    fontSize: "13px",
                    color: "#f4e4c4",
                    fontStyle: "bold",
                    align: "center"
                }).setOrigin(0.5);

                const blackText = this.add.text(100, 145, "ЧЁРНЫЕ\n" + blackOff + " / 15", {
                    fontFamily: "Arial",
                    fontSize: "13px",
                    color: "#f4e4c4",
                    fontStyle: "bold",
                    align: "center"
                }).setOrigin(0.5);

                this.addDynamic(whiteText);
                this.addDynamic(blackText);

                const activeX = game.turn === "white" ? 1100 : 100;
                const activeColor = game.turn === "white" ? C.cream : C.black;
                const marker = this.add.graphics();
                marker.fillStyle(activeColor, 0.95);
                marker.fillCircle(activeX, game.turn === "white" ? 560 : 215, 9);
                marker.lineStyle(2, C.gold, 0.9);
                marker.strokeCircle(activeX, game.turn === "white" ? 560 : 215, 9);
                this.addDynamic(marker);
            }

            renderState(data) {
                if (!data || !data.game) return;

                const previousTurnKey = lastTurnKey;
                const previousGame = this.lastRenderedGame;
                currentState = data;

                const game = data.game;
                this.lastRenderedGame = game;
                const player = data.player;

                const newTurnKey =
                    `${game.turn}:${(game.dice || []).join(",")}`;

                const previousHadDice =
                    previousTurnKey !== null &&
                    previousTurnKey.split(":").slice(1).join(":").length > 0;
                const hasDice = (game.dice || []).length > 0;

                if (
                    game.status === "playing" &&
                    hasDice &&
                    (previousTurnKey === null || !previousHadDice)
                ) {
                    boardDiceRollRequested = true;
                }

                // A reduced dice list means a die was just used, not a new turn.
                // Keep the selected checker when the remaining dice are a subset
                // of the previous roll (including repeated values on doubles).
                const previousDice = [...(previousGame?.dice || [])];
                const remainingDiceBelongToRoll = (game.dice || []).every(value => {
                    const index = previousDice.indexOf(value);
                    if (index < 0) return false;
                    previousDice.splice(index, 1);
                    return true;
                });

                if (
                    previousGame &&
                    (
                        previousGame.turn !== game.turn ||
                        !remainingDiceBelongToRoll
                    )
                ) {
                    selectedPoint = null;
                }

                lastTurnKey = newTurnKey;

                if (
                    selectedPoint !== null &&
                    (
                        !game.board[selectedPoint - 1] ||
                        game.board[selectedPoint - 1][player] <= 0
                    )
                ) {
                    selectedPoint = null;
                }

                this.clearDynamicObjects();

                const movingRoute = pendingAnimationMoves;
                const finalMove = movingRoute?.[movingRoute.length - 1];

                for (let point = 1; point <= 24; point++) {
                    const position = pointPosition(point);
                    const stack = game.board[point - 1];
                    const whiteCount = Math.max(
                        0,
                        stack.white - (
                            finalMove &&
                            player === "white" &&
                            !finalMove.bear_off &&
                            finalMove.to === point ? 1 : 0
                        )
                    );
                    const blackCount = Math.max(
                        0,
                        stack.black - (
                            finalMove &&
                            player === "black" &&
                            !finalMove.bear_off &&
                            finalMove.to === point ? 1 : 0
                        )
                    );

                    this.drawCheckerStack(
                        position,
                        whiteCount,
                        "white",
                        point === selectedPoint &&
                        player === "white",
                        point
                    );

                    this.drawCheckerStack(
                        position,
                        blackCount,
                        "black",
                        point === selectedPoint &&
                        player === "black",
                        point
                    );
                }

                this.drawLegalHints(game, player);
                this.drawOffCounters(game);
                const boardDice = this.drawBoardDice(game);
                if (pendingAnimationMoves) {
                    this.animateCheckerSequence(previousGame, game, pendingAnimationMoves);
                    pendingAnimationMoves = null;
                } else {
                    this.animateCheckerMove(previousGame, game);
                }
                if (boardDiceRollRequested && boardDice.length) {
                    boardDice.forEach((die, index) => {
                        const targetX = die.x;
                        const targetY = die.y;
                        die.x += index % 2 ? 105 : -105;
                        die.y -= 150 + index * 12;
                        die.angle = index % 2 ? -900 : 900;
                        die.setScale(0.45);
                        this.tweens.add({
                            targets: die,
                            x: targetX,
                            y: targetY,
                            angle: 0,
                            scaleX: 1,
                            scaleY: 1,
                            duration: 1250,
                            delay: index * 90,
                            ease: "Bounce.easeOut"
                        });
                    });
                    boardDiceRollRequested = false;
                }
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

    socket.on("game_state", data => {
        stopDiceAnimation();

        finishPendingAction();

        disconnected = false;

        const continuationPoint = preferredNextPoint;
        preferredNextPoint = null;
        const nextMoves = data.game?.legal_moves ?? data.legal_moves ?? [];
        const canContinueSameChecker =
            continuationPoint !== null &&
            data.game?.turn === data.player &&
            nextMoves.some(move => move.from === continuationPoint);

        if (canContinueSameChecker) {
            selectedPoint = continuationPoint;
        }

        // Select the continuing checker before rendering so its animation
        // is not destroyed by a second render immediately after the update.
        updateBoard(data);

        if (data.game?.status === "finished") {
            selectedPoint = null;
            pendingAction = false;
            showMessage(
                data.game.winner === data.player
                    ? "Поздравляем! Ты победил!"
                    : "Партия завершена."
            );
        } else if (data.bot && data.game?.turn !== data.player) {
            const botHasDice =
                (data.game?.dice || []).length > 0 ||
                (data.game?.used_dice || []).length > 0;
            showMessage(
                botHasDice
                    ? "Бот бросил кости и перемещает шашки..."
                    : "Ход бота..."
            );
        } else if (data.game?.turn === data.player) {
            const hasDice =
                (data.game?.dice || []).length > 0 ||
                (data.game?.used_dice || []).length > 0;
            const hasMoves = (data.game?.legal_moves || []).length > 0;

            if (!hasDice) {
                showMessage("Твой ход — брось кости.");
            } else if (!hasMoves) {
                showMessage("Нет доступных ходов. Нажми «Завершить ход».");
            } else {
                showMessage(
                    "Выбери подсвеченную шашку, затем конечный пункт. " +
                    "Обе кости можно пройти одной шашкой."
                );
            }
        }

        if (canContinueSameChecker && data.game?.status !== "finished") {
            showMessage("Продолжи ход этой шашкой: выбери подсвеченный пункт.");
        }
    });

    socket.on("game_created", () => {
        stopDiceAnimation();
        selectedPoint = null;
        preferredNextPoint = null;
        finishPendingAction();
        createGame();
    });

    socket.on("game_joined", () => {
        stopDiceAnimation();
        selectedPoint = null;
        finishPendingAction();
        createGame();
    });

    socket.on("game_rejoined", () => {
        stopDiceAnimation();
        selectedPoint = null;
        pendingAnimationMoves = null;
        disconnected = false;
        finishPendingAction();
        createGame();
    });

    socket.on("game_error", data => {
        stopDiceAnimation();
        boardDiceRollRequested = false;
        pendingAnimationMoves = null;
        preferredNextPoint = null;
        finishPendingAction();

        showMessage(data?.message || "Ошибка игры.");

        if (boardScene && currentState) {
            boardScene.renderState(currentState);
        }
    });

    socket.on("opponent_disconnected", data => {
        showMessage(
            data?.message || "Соперник отключился. Ожидаем его возвращения."
        );

        updateControls();
    });

    socket.on("session_replaced", data => {
        sessionReplaced = true;
        pendingAction = true;

        clearActionTimeout();
        selectedPoint = null;
        stopDiceAnimation();
        updateControls();

        showMessage(
            data?.message ||
            "Игра открыта в другом окне. Обнови страницу для продолжения."
        );
    });

    socket.on("connect", () => {
        disconnected = false;
        updateControls();
    });

    socket.on("disconnect", () => {
        disconnected = true;
        pendingAction = false;

        clearActionTimeout();
        stopDiceAnimation();

        updateControls();

        const gameScreen = document.getElementById("game-screen");

        if (gameScreen && !gameScreen.classList.contains("hidden")) {
            showMessage(
                "Соединение потеряно. Пытаемся восстановить связь..."
            );
        }
    });

    if (rollButton) {
        rollButton.addEventListener("click", () => {
            const game = getGame();

            if (
                !game ||
                game.status !== "playing" ||
                game.turn !== currentState?.player ||
                (game.dice || []).length > 0 ||
                (game.used_dice || []).length > 0
            ) {
                return;
            }

            if (!beginPendingAction("Бросаем кости...")) {
                return;
            }

            selectedPoint = null;

            boardDiceRollRequested = true;

            socket.emit("roll_dice");
        });
    }

    if (finishButton) {
        finishButton.addEventListener("click", () => {
            const game = getGame();

            if (
                !game ||
                game.status !== "playing" ||
                game.turn !== currentState?.player ||
                (!(game.dice || []).length && !(game.used_dice || []).length) ||
                getLegalMoves().length > 0
            ) {
                return;
            }

            if (!beginPendingAction("Передаём ход сопернику...")) {
                return;
            }

            selectedPoint = null;

            socket.emit("finish_turn");
        });
    }

    const backButton = document.getElementById("back-to-menu");

    if (backButton) {
        backButton.addEventListener("click", () => {
            stopDiceAnimation();
            selectedPoint = null;

            if (boardScene && currentState) {
                boardScene.renderState(currentState);
            }
        });
    }

    updateControls();
})();
