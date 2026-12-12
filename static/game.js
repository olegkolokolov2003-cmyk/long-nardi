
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
    let autoFinishTurnKey = null;

    const container = document.getElementById("board-container");
    const rollButton = document.getElementById("roll-dice");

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
