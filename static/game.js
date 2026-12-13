
(() => {
    "use strict";

    const socket = window.nardiSocket;

    if (!socket || typeof Phaser === "undefined") {
        console.error("Не загружен Socket.IO или Phaser.");
        return;
    }

    const WIDTH = 675;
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
    let autoFinishTurnKey = null;

    const container = document.getElementById("board-container");
    const rollButton = document.getElementById("roll-dice");
    const finishButton = document.getElementById("finish-turn");

    if (!container) {
        console.error("Не найден board-container.");
        return;
    }

    container.style.width = "100%";
    container.style.aspectRatio = "1 / 1";

    function pointPosition(point) {
        // Six points in each quadrant of the top-down ebony board photo.
        if (point >= 1 && point <= 6) {
            return { x: 603.375 - (point - 1) * 43.875, y: 570, side: "bottom" };
        }
        if (point >= 7 && point <= 12) {
            return { x: 291 - (point - 7) * 43.875, y: 570, side: "bottom" };
        }
        if (point >= 13 && point <= 18) {
            return { x: 71.7 + (point - 13) * 43.875, y: 105, side: "top" };
        }
        return { x: 384 + (point - 19) * 43.875, y: 105, side: "top" };
    }

    // Keep short stacks visibly separated while fitting all 15 checkers
    // inside the same triangular point without clipping.
    function getCheckerSpacing(count) {
        const visible = Math.max(1, Math.min(15, count));
        return visible <= 1 ? 0 : Math.min(24, 210 / (visible - 1));
    }

    function getCheckerStackY(side, count) {
        const visible = Math.max(1, Math.min(15, count));
        const spacing = getCheckerSpacing(visible);
        return side === "top"
            ? 105 + (visible - 1) * spacing
            : 570 - (visible - 1) * spacing;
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
                // The board is drawn in a true top-down coordinate system.
                // No perspective photograph or image transform is used.
                this.load.svg("checker-white", "/static/checker-white.svg?v=20261214-topdown-17", {
                    width: 256,
                    height: 256
                });
                this.load.svg("checker-black", "/static/checker-black.svg?v=20261214-topdown-17", { width: 256, height: 256 });
                for (let value = 1; value <= 6; value++) {
                    this.load.svg(`die-${value}`, `/static/die-${value}.svg?v=20261214-topdown-17`, { width: 256, height: 256 });
                }
            }

            create() {
                boardScene = this;

                this.drawBoard();
                this.createPointZones();
                this.createOffZones();

                // Board-wide hit testing keeps clicks reliable even when
                // the visible checker stack or its count label is on top.
                this.input.on("pointerdown", pointer => {
                    // isDown works for mouse, touch and pen pointers.
                    // leftButtonDown() can be false for some touch browsers.
                    if (!pointer.isDown) return;
                    const x = pointer.worldX;
                    const y = pointer.worldY;
                    if (x < 0 || x > 675 || y < 20 || y > 655) return;
                    // The vertical center hinge is not a playable point.
                    if (x > 317.5 && x < 357.5) return;

                    const centers = [71.7, 115.575, 159.45, 203.325, 247.2, 291.075, 384, 427.875, 471.75, 515.625, 559.5, 603.375];
                    let nearestIndex = 0;
                    let nearestDistance = Infinity;
                    centers.forEach((center, index) => {
                        const distance = Math.abs(x - center);
                        if (distance < nearestDistance) {
                            nearestDistance = distance;
                            nearestIndex = index;
                        }
                    });
                    if (nearestDistance > 22) return;

                    let point;
                    if (y < 337) {
                        point = nearestIndex < 6
                            ? 13 + nearestIndex
                            : 19 + nearestIndex - 6;
                    } else {
                        point = nearestIndex < 6
                            ? 12 - nearestIndex
                            : 6 - (nearestIndex - 6);
                    }
                    this.handlePointClick(point);
                });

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
                const g = this.add.graphics();
                g.setDepth(-20);

                // Square, straight-on board: outer walnut frame and flat playing field.
                g.fillStyle(0x080b0d, 1);
                g.fillRoundedRect(5, 5, 665, 665, 15);
                g.lineStyle(2, 0xd0a66a, 0.82);
                g.strokeRoundedRect(7, 7, 661, 661, 14);

                g.fillStyle(0x342116, 1);
                g.fillRoundedRect(17, 17, 641, 641, 9);
                g.lineStyle(2, 0x8f633d, 0.8);
                g.strokeRoundedRect(19, 19, 637, 637, 8);

                // Four perfectly aligned playing quadrants with a central bar.
                g.fillStyle(0x241811, 1);
                g.fillRoundedRect(31, 31, 613, 613, 3);
                g.fillStyle(0x38271d, 1);
                g.fillRect(317, 31, 41, 613);
                g.lineStyle(1, 0x9a754f, 0.75);
                g.lineBetween(317, 31, 317, 644);
                g.lineBetween(358, 31, 358, 644);
                g.lineStyle(1, 0x120d0a, 0.9);
                g.lineBetween(337.5, 31, 337.5, 644);

                // Subtle straight wood-grain lines; every line stays parallel to the frame.
                for (let i = 0; i < 18; i++) {
                    const y = 42 + i * 34;
                    g.lineStyle(1, i % 2 ? 0x9b7651 : 0x0c0907, 0.10);
                    g.lineBetween(34, y, 313, y);
                    g.lineBetween(362, y, 641, y);
                }

                // Exactly six points in each quadrant. Their bases share one line,
                // and their tips terminate symmetrically at the center.
                for (let point = 1; point <= 24; point++) {
                    const pos = pointPosition(point);
                    const top = pos.side === "top";
                    const baseY = top ? 43 : 632;
                    const tipY = top ? 315 : 360;
                    const half = 19.2;
                    const light = point % 2 === 0;
                    const fill = light ? 0xc5a27a : 0x60432f;

                    g.fillStyle(0x080605, 0.48);
                    g.beginPath();
                    g.moveTo(pos.x - half + 2, baseY + (top ? 3 : -3));
                    g.lineTo(pos.x + half + 2, baseY + (top ? 3 : -3));
                    g.lineTo(pos.x + 2, tipY + 3);
                    g.closePath();
                    g.fillPath();

                    g.fillStyle(fill, 1);
                    g.beginPath();
                    g.moveTo(pos.x - half, baseY);
                    g.lineTo(pos.x + half, baseY);
                    g.lineTo(pos.x, tipY);
                    g.closePath();
                    g.fillPath();

                    g.lineStyle(1, light ? 0xf0d8b2 : 0xa17a56, 0.5);
                    g.lineBetween(pos.x - half + 2, baseY + (top ? 2 : -2), pos.x, tipY - (top ? 3 : -3));
                    g.lineStyle(1, 0x160f0a, 0.65);
                    g.lineBetween(pos.x + half - 2, baseY + (top ? 2 : -2), pos.x, tipY - (top ? 3 : -3));
                }

                // Number plates are centered on the same twelve fixed columns.
                for (let point = 1; point <= 24; point++) {
                    const pos = pointPosition(point);
                    const labelY = pos.side === "top" ? 26 : 649;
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

                    const zoneY = pos.side === "top" ? 185 : 490;
                    const zone = this.add.zone(pos.x, zoneY, 56, 274);
                    // Clicks are routed by the board-wide hit test above.
                    zone.setVisible(false);
                }
            }

            createOffZones() {
                // Keep the bear-off hit areas inside the outer rails.
                // The old wide zones overlapped points 1 and 13, so one tap
                // could reach both the point handler and the bear-off handler.
                const whiteZone = this.add.zone(650, 515, 40, 120);
                whiteZone.setInteractive();

                whiteZone.on("pointerdown", () => {
                    this.handleBearOffClick("white");
                });

                const blackZone = this.add.zone(25, 160, 40, 120);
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
                checker.setDisplaySize(38, 38);
                checker.setDepth(10);
                // Input is handled by the full-point overlay, not tiny stacked sprites.
                this.addDynamic(checker);

                if (selected) {
                    const ring = this.add.container(position.x, y).setDepth(11);
                    const outline = this.add.graphics();
                    outline.lineStyle(2.2, C.selected, 0.98);
                    outline.strokeCircle(0, 0, 21);
                    ring.add(outline);
                    this.addDynamic(ring);
                    this.tweens.add({
                        targets: ring,
                        alpha: { from: 0.72, to: 1 },
                        scale: { from: 0.96, to: 1.035 },
                        duration: 900,
                        ease: "Sine.easeInOut",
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
                const spacing = getCheckerSpacing(visible);

                for (let i = 0; i < visible; i++) {
                    const y =
                        position.side === "top"
                            ? 105 + i * spacing
                            : 570 - i * spacing;

                    this.drawChecker(
                        position,
                        y,
                        color,
                        selected && i === visible - 1,
                        point
                    );
                }

            }

            animateCheckerHop(checker, targetX, targetY, duration, onComplete) {
                const startX = checker.x;
                const startY = checker.y;
                const baseScaleX = checker.scaleX;
                const baseScaleY = checker.scaleY;
                const lift = Math.min(
                    78,
                    Math.max(34, Math.hypot(targetX - startX, targetY - startY) * 0.12)
                );
                const controlX = (startX + targetX) / 2;
                const controlY = (startY + targetY) / 2 - lift;
                const progress = { value: 0 };

                this.tweens.add({
                    targets: progress,
                    value: 1,
                    duration,
                    ease: "Sine.easeInOut",
                    onUpdate: () => {
                        const t = progress.value;
                        const inverse = 1 - t;
                        const x =
                            inverse * inverse * startX +
                            2 * inverse * t * controlX +
                            t * t * targetX;
                        const y =
                            inverse * inverse * startY +
                            2 * inverse * t * controlY +
                            t * t * targetY;
                        checker.setPosition(x, y);
                        const squash = 1 + Math.sin(Math.PI * t) * 0.08;
                        checker.setScale(baseScaleX * squash, baseScaleY * squash);
                    },
                    onComplete: () => {
                        checker.setPosition(targetX, targetY);
                        checker.setScale(baseScaleX, baseScaleY);
                        if (onComplete) onComplete();
                    }
                });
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
                    const sourceY = getCheckerStackY(sourcePosition.side, oldCount);

                    let targetPosition;
                    let targetY;
                    if (destinationPoint) {
                        targetPosition = pointPosition(destinationPoint);
                        const newCount = game.board[destinationPoint - 1][color] || 1;
                        targetY = getCheckerStackY(targetPosition.side, newCount);
                    } else {
                        targetPosition = {
                            x: color === "white" ? 630 : 45,
                            side: color === "white" ? "bottom" : "top"
                        };
                        targetY = color === "white" ? 515 : 160;
                    }

                    const ghost = this.drawChecker(
                        sourcePosition, sourceY, color, false
                    );
                    ghost.setDepth(30);
                    this.animateCheckerHop(
                        ghost,
                        targetPosition.x,
                        targetY,
                        560,
                        () => ghost.destroy()
                    );
                    break;
                }
            }

            animateCheckerSequence(previousGame, game, moves) {
                if (!previousGame?.board || !moves?.length) return;

                const color = currentState?.player;
                const startPoint = moves[0].from;
                const startPosition = pointPosition(startPoint);
                const startCount = previousGame.board[startPoint - 1][color] || 1;
                const startY = getCheckerStackY(startPosition.side, startCount);

                const ghost = this.drawChecker(startPosition, startY, color, false);
                ghost.setDepth(60);

                const targets = [];
                let simulated = previousGame;
                for (const move of moves) {
                    if (move.bear_off || move.to === null) {
                        targets.push({
                            x: color === "white" ? 630 : 45,
                            y: color === "white" ? 515 : 160
                        });
                        break;
                    }

                    const position = pointPosition(move.to);
                    const count = simulated.board[move.to - 1][color] || 0;
                    const y = position.side === "top"
                        ? 105 + count * getCheckerSpacing(count + 1)
                        : 570 - count * getCheckerSpacing(count + 1);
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
                    this.animateCheckerHop(
                        ghost,
                        targets[index].x,
                        targets[index].y,
                        430,
                        () => fly(index + 1)
                    );
                };
                fly(0);
            }

            drawLegalHints(game, player) {
                if (game.status !== "playing" || game.turn !== player) return;
                const routes = getLegalRoutes();

                if (selectedPoint !== null) {
                    const targets = new Set();
                    for (const route of routes) {
                        if (route.from !== selectedPoint) continue;
                        if (route.bear_off === true) {
                            const x = player === "white" ? 630 : 45;
                            const y = player === "white" ? 515 : 160;
                            const marker = this.add.graphics().setDepth(21);
                            marker.lineStyle(2, C.legal, 0.95);
                            marker.strokeRoundedRect(x - 24, y - 24, 48, 48, 8);
                            marker.fillStyle(C.legal, 0.08);
                            marker.fillRoundedRect(x - 24, y - 24, 48, 48, 8);
                            this.addDynamic(marker);
                        } else if (Number.isInteger(route.to) && route.to >= 1 && route.to <= 24) {
                            targets.add(route.to);
                        }
                    }

                    for (const point of targets) {
                        const pos = pointPosition(point);
                        const count = game.board[point - 1][player] || 0;
                        const visible = Math.min(count, 15);
                        const y = pos.side === "top"
                            ? 105 + visible * getCheckerSpacing(visible + 1)
                            : 570 - visible * getCheckerSpacing(visible + 1);
                        const marker = this.add.container(pos.x, y).setDepth(21);
                        const halo = this.add.graphics();
                        halo.fillStyle(C.legal, 0.10);
                        halo.fillCircle(0, 0, 17);
                        halo.lineStyle(2, C.legal, 0.98);
                        halo.strokeCircle(0, 0, 12);
                        halo.fillStyle(0xf4fff8, 1);
                        halo.fillCircle(0, 0, 3.2);
                        marker.add(halo);
                        this.addDynamic(marker);
                        this.tweens.add({
                            targets: marker,
                            alpha: { from: 0.72, to: 1 },
                            scale: { from: 0.92, to: 1.06 },
                            duration: 820,
                            ease: "Sine.easeInOut",
                            yoyo: true,
                            repeat: -1
                        });
                    }
                } else {
                    const sources = new Set(routes.map(route => route.from));
                    for (const point of sources) {
                        const pos = pointPosition(point);
                        const count = game.board[point - 1][player] || 1;
                        const visible = Math.min(count, 15);
                        const y = getCheckerStackY(pos.side, visible);
                        const marker = this.add.graphics().setDepth(20);
                        marker.lineStyle(1.7, C.gold, 0.9);
                        marker.strokeCircle(pos.x, y, 20);
                        marker.fillStyle(C.gold, 0.07);
                        marker.fillCircle(pos.x, y, 22);
                        this.addDynamic(marker);
                    }
                }
            }

            drawBoardDice(game) {
                const remaining = Array.isArray(game.dice) ? game.dice : [];
                const used = Array.isArray(game.used_dice) ? game.used_dice : [];
                const values = [...remaining, ...used];
                const centerX = 337.5;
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

                const isDoubleRoll = values.length > 2;
                const size = isDoubleRoll ? 30 : 42;
                const positions = isDoubleRoll
                    ? values.map((_, index) => ({
                        x: centerX + (index % 2 ? 18 : -18),
                        y: centerY - 18 + Math.floor(index / 2) * 36
                    }))
                    : values.map((_, index) => ({
                        x: centerX + (index === 0 ? -24 : 24),
                        y: centerY
                    }));
                const diceObjects = [];
                values.forEach((value, index) => {
                    const { x, y } = positions[index];
                    const isUsed = index >= remaining.length;
                    const die = this.add.image(x, y, `die-${value}`)
                        .setDisplaySize(size, size)
                        .setAlpha(isUsed ? 0.42 : 1)
                        .setDepth(26);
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
                whitePlate.fillRoundedRect(580, 472, 90, 56, 6);
                whitePlate.lineStyle(1, 0xd0a66a, 0.55);
                whitePlate.strokeRoundedRect(580, 472, 90, 56, 6);
                this.addDynamic(whitePlate);

                const blackPlate = this.add.graphics();
                blackPlate.fillStyle(0x4b2818, 0.96);
                blackPlate.fillRoundedRect(5, 117, 90, 56, 6);
                blackPlate.lineStyle(1, 0xd0a66a, 0.55);
                blackPlate.strokeRoundedRect(5, 117, 90, 56, 6);
                this.addDynamic(blackPlate);

                const whiteText = this.add.text(625, 500, "БЕЛЫЕ\n" + whiteOff + " / 15", {
                    fontFamily: "Arial",
                    fontSize: "13px",
                    color: "#f4e4c4",
                    fontStyle: "bold",
                    align: "center"
                }).setOrigin(0.5);

                const blackText = this.add.text(50, 145, "ЧЁРНЫЕ\n" + blackOff + " / 15", {
                    fontFamily: "Arial",
                    fontSize: "13px",
                    color: "#f4e4c4",
                    fontStyle: "bold",
                    align: "center"
                }).setOrigin(0.5);

                this.addDynamic(whiteText);
                this.addDynamic(blackText);

                const activeX = game.turn === "white" ? 630 : 45;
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
                        const baseScaleX = die.scaleX;
                        const baseScaleY = die.scaleY;
                        const direction = index % 2 ? 1 : -1;
                        const delay = index * 75;

                        // A soft contact shadow makes the throw feel grounded
                        // instead of looking like a flat icon spinning in place.
                        const shadow = this.add.ellipse(
                            targetX + direction * 150,
                            targetY + 35,
                            34,
                            13,
                            0x000000,
                            0.08
                        ).setDepth(24);
                        this.addDynamic(shadow);

                        die.x = targetX + direction * 178;
                        die.y = targetY - 132 - index * 12;
                        die.angle = index % 2 ? -1260 : 1440;
                        die.setScale(baseScaleX * 0.58, baseScaleY * 0.58);

                        this.tweens.add({
                            targets: shadow,
                            x: targetX,
                            y: targetY + 34,
                            scaleX: 1.75,
                            scaleY: 1.25,
                            alpha: 0.34,
                            duration: 980,
                            delay,
                            ease: "Sine.easeOut"
                        });

                        this.tweens.add({
                            targets: die,
                            x: targetX,
                            y: targetY,
                            angle: 0,
                            scaleX: baseScaleX,
                            scaleY: baseScaleY,
                            duration: 980,
                            delay,
                            ease: "Bounce.easeOut",
                            onComplete: () => {
                                if (!die.active) return;
                                this.tweens.add({
                                    targets: die,
                                    angle: index % 2 ? 1.5 : -1.5,
                                    duration: 75,
                                    yoyo: true,
                                    ease: "Sine.easeInOut"
                                });
                            }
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
            // 675 × 675 logical board at 3.2× renders at high density.
            resolution: 3.2,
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
                showMessage("Нет доступных ходов — автоматически передаём ход.");
            } else {
                showMessage(
                    "Выбери шашку, затем подсвеченный пункт назначения. " +
                    "Обе кости можно пройти одной шашкой."
                );
            }

            if (
                data.game?.status === "playing" &&
                data.game.turn === data.player &&
                hasDice &&
                !hasMoves &&
                socket.connected &&
                data.players?.white &&
                data.players?.black
            ) {
                const turnNumber = data.game.turn_number?.[data.player] ?? 0;
                const finishKey = `${data.game.turn}:${turnNumber}:${(data.game.dice || []).join(",")}:${(data.game.used_dice || []).join(",")}`;
                if (autoFinishTurnKey !== finishKey && beginPendingAction("Нет доступных ходов — передаём ход...")) {
                    autoFinishTurnKey = finishKey;
                    socket.emit("finish_turn");
                }
            }
        }

        if (canContinueSameChecker && data.game?.status !== "finished") {
            showMessage("Продолжи ход этой шашкой: выбери подсвеченный пункт.");
        }
    });

    socket.on("game_created", () => {
        selectedPoint = null;
        preferredNextPoint = null;
        finishPendingAction();
        createGame();
    });

    socket.on("game_joined", () => {
        selectedPoint = null;
        finishPendingAction();
        createGame();
    });

    socket.on("game_rejoined", () => {
        selectedPoint = null;
        pendingAnimationMoves = null;
        disconnected = false;
        finishPendingAction();
        createGame();
    });

    socket.on("game_error", data => {
        boardDiceRollRequested = false;
        pendingAnimationMoves = null;
        preferredNextPoint = null;
        autoFinishTurnKey = null;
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

    const backButton = document.getElementById("back-to-menu");

    if (backButton) {
        backButton.addEventListener("click", () => {
            selectedPoint = null;

            if (boardScene && currentState) {
                boardScene.renderState(currentState);
            }
        });
    }

    updateControls();
})();
