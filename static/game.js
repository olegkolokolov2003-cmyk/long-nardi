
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
    const fullscreenButton = document.getElementById("toggle-fullscreen");
    const gameScreenElement = document.getElementById("game-screen");

    if (!container) {
        console.error("Не найден board-container.");
        return;
    }

    container.style.width = "100%";
    container.style.aspectRatio = "1 / 1";

    // Geometry measured against the uploaded 1254x1254 board image.
    // Coordinates are in the 675x675 Phaser world, not CSS pixels.
    const BOARD_GEOMETRY = {
        // Pixel-measured from the 1254x1254 photographic board asset,
        // converted to the 675x675 Phaser world.
        // Checker centers sit one radius inside the board rails; the 15-piece
        // stacks stop before the narrow tips instead of spilling over them.
        topBaseY: 37,
        bottomBaseY: 605,
        topTriangleTipY: 242,
        bottomTriangleTipY: 375,
        stackTravel: { top: 189, bottom: 213 },
        pointCenters: [97, 135, 172, 210, 248, 286, 382, 420, 458, 496, 534, 572],
        centerGapLeft: 307,
        centerGapRight: 362,
        checkerSize: 33
    };

    // Centers of the 24 printed triangle axes, measured from the uploaded board.
    // One array drives both drawing and point hit-testing.
    const POINT_X = [
        572, 534, 496, 458, 420, 382,
        286, 248, 210, 172, 135, 97,
        97, 135, 172, 210, 248, 286,
        382, 420, 458, 496, 534, 572
    ];

    function pointPosition(point) {
        const side = point <= 12 ? "bottom" : "top";
        return {
            x: POINT_X[point - 1],
            y: side === "top" ? BOARD_GEOMETRY.topBaseY : BOARD_GEOMETRY.bottomBaseY,
            side
        };
    }

    function getCheckerSpacing(count, side) {
        // Fixed pitch per half-board: adding a checker never distorts the stack.
        return BOARD_GEOMETRY.stackTravel[side] / 14;
    }

    function getCheckerStackY(side, count) {
        const visible = Math.max(1, Math.min(15, count));
        const offset = (visible - 1) * getCheckerSpacing(visible, side);
        return side === "top"
            ? BOARD_GEOMETRY.topBaseY + offset
            : BOARD_GEOMETRY.bottomBaseY - offset;
    }

    function getNextCheckerY(side, count) {
        const visible = Math.max(0, Math.min(14, count));
        const offset = visible * getCheckerSpacing(visible + 1, side);
        return side === "top"
            ? BOARD_GEOMETRY.topBaseY + offset
            : BOARD_GEOMETRY.bottomBaseY - offset;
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
                // Use the actual approved photographic board, not a vector redraw.
                this.load.image("board-art", "/static/34cf91da-bb09-4854-a247-439d5e1f26d3.png?v=20261214-new-board-01");
                // Photorealistic checker textures: real ivory and ebony grain,
                // replacing the old glossy vector illustrations.
                this.load.image("checker-white", "/static/checker-white-real.webp?v=20261215-real-03");
                this.load.image("checker-black", "/static/checker-black-real.webp?v=20261215-real-03");
                for (let value = 1; value <= 6; value++) {
                    this.load.svg(`die-${value}`, `/static/die-${value}.svg?v=20261214-precision-stack-02`, { width: 512, height: 512 });
                }
            }

            create() {
                boardScene = this;
                this.cameras.main.roundPixels = true;

                this.createCheckerShadowTexture();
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
                    if (x < 70 || x > 605 || y < 28 || y > 647) return;
                    if (x > BOARD_GEOMETRY.centerGapLeft && x < BOARD_GEOMETRY.centerGapRight) return;

                    const centers = BOARD_GEOMETRY.pointCenters;
                    let nearestIndex = 0;
                    let nearestDistance = Infinity;
                    centers.forEach((center, index) => {
                        const distance = Math.abs(x - center);
                        if (distance < nearestDistance) {
                            nearestDistance = distance;
                            nearestIndex = index;
                        }
                    });
                    if (nearestDistance > 20) return;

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

            createCheckerShadowTexture() {
                const key = "checker-contact-shadow";
                if (this.textures.exists(key)) return;

                const texture = this.textures.createCanvas(key, 128, 80);
                const context = texture.getContext();
                context.clearRect(0, 0, 128, 80);

                // Soft warm-brown contact shadow, sampled to match the board's
                // walnut lighting rather than the neutral black shadow in the source renders.
                const gradient = context.createRadialGradient(64, 40, 3, 64, 40, 40);
                gradient.addColorStop(0, "rgba(35, 17, 8, 0.48)");
                gradient.addColorStop(0.48, "rgba(35, 17, 8, 0.26)");
                gradient.addColorStop(0.78, "rgba(35, 17, 8, 0.09)");
                gradient.addColorStop(1, "rgba(35, 17, 8, 0)");
                context.fillStyle = gradient;
                context.fillRect(0, 0, 128, 80);
                texture.refresh();
            }

            drawBoard() {
                // Use the photograph as the complete board; no legacy vector redraw or labels.
                const board = this.add.image(WIDTH / 2, HEIGHT / 2, "board-art");
                board.setDisplaySize(WIDTH, HEIGHT);
                board.setDepth(-20);
            }

            createPointZones() {
                for (let point = 1; point <= 24; point++) {
                    const pos = pointPosition(point);

                    const zoneY = pos.side === "top" ? 145 : 530;
                    const zone = this.add.zone(pos.x, zoneY, 38, 220);
                    // Clicks are routed by the board-wide hit test above.
                    zone.setVisible(false);
                }
            }

            createOffZones() {
                // Keep the bear-off hit areas inside the outer rails.
                // The old wide zones overlapped points 1 and 13, so one tap
                // could reach both the point handler and the bear-off handler.
                const whiteZone = this.add.zone(651, 535, 34, 190);
                whiteZone.setInteractive();

                whiteZone.on("pointerdown", () => {
                    this.handleBearOffClick("white");
                });

                const blackZone = this.add.zone(24, 140, 34, 190);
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

            drawChecker(position, y, color, selected, point = null, stackIndex = 0) {
                const texture = color === "white"
                    ? "checker-white"
                    : "checker-black";
                const depth = 10 + stackIndex * 1.5;

                // The shadow is a separate soft contact layer. It follows the
                // checker during animation and sits between adjacent pieces.
                const contactShadow = this.add.image(
                    position.x + 1.1,
                    y + 2.8,
                    "checker-contact-shadow"
                );
                contactShadow.setDisplaySize(39, 23);
                contactShadow.setAlpha(0.82);
                contactShadow.setDepth(depth - 0.45);
                this.addDynamic(contactShadow);

                const checker = this.add.image(position.x, y, texture);
                checker.setDisplaySize(31.5, 31.5);
                checker.setDepth(depth);
                checker.contactShadow = contactShadow;
                // Warm the ivory slightly so it shares the board's amber light.
                if (color === "white") checker.setTint(0xffedcf);
                this.addDynamic(checker);

                if (selected) {
                    const ring = this.add.container(position.x, y).setDepth(depth + 1);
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
                const spacing = getCheckerSpacing(visible, position.side);

                for (let i = 0; i < visible; i++) {
                    const y = position.side === "top"
                        ? BOARD_GEOMETRY.topBaseY + i * spacing
                        : BOARD_GEOMETRY.bottomBaseY - i * spacing;

                    this.drawChecker(
                        position,
                        y,
                        color,
                        selected && i === visible - 1,
                        point,
                        i
                    );
                }

            }

            animateCheckerHop(checker, targetX, targetY, duration, onComplete) {
                const startX = checker.x;
                const startY = checker.y;
                const baseScaleX = checker.scaleX;
                const baseScaleY = checker.scaleY;
                const contactShadow = checker.contactShadow;
                const lift = Math.min(
                    58,
                    Math.max(24, Math.hypot(targetX - startX, targetY - startY) * 0.085)
                );
                const controlX = (startX + targetX) / 2;
                const middleY = (startY + targetY) / 2;
                // The checker should arc toward the center of the board,
                // not always toward the top edge (which looked wrong on
                // moves that start in the upper half).
                const towardCenter = middleY <= HEIGHT / 2 ? 1 : -1;
                const controlY = middleY + towardCenter * lift;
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
                        if (contactShadow?.active) {
                            contactShadow.setPosition(x + 1.1, y + 2.8);
                        }
                        const squash = 1 + Math.sin(Math.PI * t) * 0.035;
                        checker.setScale(baseScaleX * squash, baseScaleY * squash);
                    },
                    onComplete: () => {
                        checker.setPosition(targetX, targetY);
                        checker.setScale(baseScaleX, baseScaleY);
                        if (contactShadow?.active) {
                            contactShadow.setPosition(targetX + 1.1, targetY + 2.8);
                        }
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
                            x: color === "white" ? 639 : 36,
                            side: color === "white" ? "bottom" : "top"
                        };
                        targetY = color === "white" ? 535 : 140;
                    }

                    const ghost = this.drawChecker(
                        sourcePosition, sourceY, color, false
                    );
                    ghost.setDepth(30);
                    this.animateCheckerHop(
                        ghost,
                        targetPosition.x,
                        targetY,
                        480,
                        () => {
                            if (ghost.contactShadow?.active) ghost.contactShadow.destroy();
                            ghost.destroy();
                        }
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
                            x: color === "white" ? 639 : 36,
                            y: color === "white" ? 535 : 140
                        });
                        break;
                    }

                    const position = pointPosition(move.to);
                    const count = simulated.board[move.to - 1][color] || 0;
                    const y = getNextCheckerY(position.side, count);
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
                        if (ghost.active) {
                            if (ghost.contactShadow?.active) ghost.contactShadow.destroy();
                            ghost.destroy();
                        }
                        if (currentState && boardScene === this) {
                            this.renderState(currentState);
                        }
                        return;
                    }
                    this.animateCheckerHop(
                        ghost,
                        targets[index].x,
                        targets[index].y,
                        390,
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
                            const x = player === "white" ? 639 : 36;
                            const y = player === "white" ? 535 : 140;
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
                        const y = pos.side === "top" ? getNextCheckerY(pos.side, visible) : getNextCheckerY(pos.side, visible);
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
                if (!values.length) return [];

                // Dice sit in the central wooden channel, away from printed crowns.
                const isDoubleRoll = values.length > 2;
                const size = isDoubleRoll ? 27 : 34;
                const positions = isDoubleRoll
                    ? values.map((_, index) => ({
                        x: centerX + (index % 2 ? 17 : -17),
                        y: centerY - 17 + Math.floor(index / 2) * 34
                    }))
                    : values.map((_, index) => ({
                        x: centerX + (index === 0 ? -18 : 18),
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
                whitePlate.fillRoundedRect(610, 508, 58, 54, 6);
                whitePlate.lineStyle(1, 0xd0a66a, 0.55);
                whitePlate.strokeRoundedRect(610, 508, 58, 54, 6);
                this.addDynamic(whitePlate);

                const blackPlate = this.add.graphics();
                blackPlate.fillStyle(0x4b2818, 0.96);
                blackPlate.fillRoundedRect(7, 113, 58, 54, 6);
                blackPlate.lineStyle(1, 0xd0a66a, 0.55);
                blackPlate.strokeRoundedRect(7, 113, 58, 54, 6);
                this.addDynamic(blackPlate);

                const whiteText = this.add.text(639, 535, "БЕЛЫЕ\n" + whiteOff + " / 15", {
                    fontFamily: "Arial",
                    fontSize: "9px",
                    color: "#f4e4c4",
                    fontStyle: "bold",
                    align: "center"
                }).setOrigin(0.5);

                const blackText = this.add.text(36, 140, "ЧЁРНЫЕ\n" + blackOff + " / 15", {
                    fontFamily: "Arial",
                    fontSize: "9px",
                    color: "#f4e4c4",
                    fontStyle: "bold",
                    align: "center"
                }).setOrigin(0.5);

                this.addDynamic(whiteText);
                this.addDynamic(blackText);

                const activeX = game.turn === "white" ? 639 : 36;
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

    function syncFullscreenButton() {
        if (!fullscreenButton || !gameScreenElement) return;
        const active = gameScreenElement.classList.contains("is-fullscreen");
        fullscreenButton.textContent = active ? "Выйти из полного экрана" : "На весь экран";
        fullscreenButton.setAttribute("aria-pressed", active ? "true" : "false");
    }

    if (fullscreenButton && gameScreenElement) {
        fullscreenButton.addEventListener("click", async () => {
            const entering = !gameScreenElement.classList.contains("is-fullscreen");
            if (entering) {
                gameScreenElement.classList.add("is-fullscreen");
                try {
                    if (gameScreenElement.requestFullscreen && !document.fullscreenElement) {
                        await gameScreenElement.requestFullscreen();
                    }
                } catch (error) {
                    // CSS full-screen fallback remains available on mobile browsers.
                }
            } else {
                gameScreenElement.classList.remove("is-fullscreen");
                try {
                    if (document.fullscreenElement === gameScreenElement) {
                        await document.exitFullscreen();
                    }
                } catch (error) {
                    // The page-level fallback is still exited.
                }
            }
            syncFullscreenButton();
            if (gameInstance) gameInstance.scale.refresh();
        });

        document.addEventListener("fullscreenchange", () => {
            if (!document.fullscreenElement && gameScreenElement.classList.contains("is-fullscreen")) {
                gameScreenElement.classList.remove("is-fullscreen");
            }
            syncFullscreenButton();
            if (gameInstance) gameInstance.scale.refresh();
        });

        window.addEventListener("resize", () => {
            if (gameInstance) gameInstance.scale.refresh();
        });
        window.addEventListener("orientationchange", () => {
            window.setTimeout(() => {
                if (gameInstance) gameInstance.scale.refresh();
            }, 120);
        });
        syncFullscreenButton();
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
