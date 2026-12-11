
function startGame() {
    const screen = document.createElement("main");
    screen.className = "game-screen";

    screen.innerHTML = `
        <div class="ln-top">
            <div>
                <div class="ln-logo">LONG <span>NARDI</span></div>
                <div class="ln-subtitle">CLASSIC BACKGAMMON</div>
            </div>
            <button class="ln-back" id="back-menu">← МЕНЮ</button>
        </div>

        <div class="ln-players">
            <div class="ln-player">
                <div class="ln-avatar ln-avatar-white">W</div>
                <div><b>Вы</b><small>БЕЛЫЕ</small></div>
            </div>
            <div class="ln-match">НОВАЯ ИГРА</div>
            <div class="ln-player ln-player-right">
                <div><b>Соперник</b><small>ЧЁРНЫЕ</small></div>
                <div class="ln-avatar ln-avatar-black">B</div>
            </div>
        </div>

        <div class="ln-board-frame">
            <canvas id="nardi-canvas"></canvas>
        </div>

        <div class="ln-controls">
            <div class="ln-dice" id="dice-area">
                <div class="ln-die">?</div>
                <div class="ln-die">?</div>
            </div>
            <div class="ln-control-info">
                <div class="ln-status" id="game-status">Бросьте кубики</div>
                <div class="ln-hint">Ожидание вашего хода</div>
            </div>
            <button class="ln-roll" id="roll-button">БРОСИТЬ КУБИКИ</button>
        </div>
    `;

    const style = document.createElement("style");
    style.id = "long-nardi-canvas-style";
    style.textContent = `
        .game-screen {
            min-height:100vh;
            padding:22px;
            box-sizing:border-box;
            background:
                radial-gradient(ellipse at 50% 35%, #29332d 0%, #111915 55%, #090e0c 100%);
            color:#f3e5c8;
            font-family:Arial,sans-serif;
        }
        .ln-top {
            max-width:1180px;
            margin:0 auto 22px;
            display:flex;
            align-items:center;
            justify-content:space-between;
        }
        .ln-logo {
            font-size:27px;
            font-weight:900;
            letter-spacing:3px;
            color:#f2d5a0;
        }
        .ln-logo span {color:#a77b43}
        .ln-subtitle {
            margin-top:4px;
            font-size:10px;
            letter-spacing:3px;
            color:#8f9b8d;
        }
        .ln-back {
            padding:11px 18px;
            color:#d9c5a0;
            background:#202b25;
            border:1px solid #53604e;
            border-radius:8px;
            cursor:pointer;
        }
        .ln-players {
            max-width:1080px;
            margin:0 auto 14px;
            display:flex;
            align-items:center;
            justify-content:space-between;
        }
        .ln-player {
            display:flex;
            align-items:center;
            gap:12px;
            font-size:14px;
        }
        .ln-player b,.ln-player small {display:block}
        .ln-player small {
            margin-top:4px;
            color:#9b9b88;
            font-size:10px;
            letter-spacing:2px;
        }
        .ln-player-right {text-align:right}
        .ln-avatar {
            width:39px;height:39px;
            border-radius:50%;
            display:grid;
            place-items:center;
            font-weight:bold;
            border:2px solid #b99561;
        }
        .ln-avatar-white {
            color:#342719;
            background:linear-gradient(145deg,#fff4d8,#bca47c);
        }
        .ln-avatar-black {
            color:#eee;
            background:linear-gradient(145deg,#53534e,#10100e);
        }
        .ln-match {
            color:#b4a17e;
            font-size:11px;
            letter-spacing:2px;
        }
        .ln-board-frame {
            width:100%;
            max-width:1120px;
            margin:auto;
            padding:10px;
            box-sizing:border-box;
            border-radius:15px;
            background:linear-gradient(135deg,#d3a66b,#70401e,#c38c4e,#4c2917);
            box-shadow:0 22px 65px #000a, inset 0 1px 2px #ffe1a0;
        }
        #nardi-canvas {
            display:block;
            width:100%;
            height:auto;
            border-radius:8px;
        }
        .ln-controls {
            max-width:1080px;
            margin:20px auto 0;
            display:flex;
            align-items:center;
            justify-content:center;
            gap:22px;
            flex-wrap:wrap;
        }
        .ln-dice {display:flex;gap:9px}
        .ln-die {
            width:45px;height:45px;
            display:grid;place-items:center;
            border-radius:9px;
            background:linear-gradient(145deg,#fff8e9,#d6c5a4);
            color:#39291b;
            font-size:24px;
            font-weight:bold;
            box-shadow:0 4px 9px #0008,inset 0 1px 3px white;
        }
        .ln-status {font-weight:bold;font-size:14px}
        .ln-hint {margin-top:5px;color:#9b9b8c;font-size:11px}
        .ln-roll {
            padding:15px 25px;
            border:1px solid #e4c184;
            border-radius:8px;
            color:#2b1c0e;
            background:linear-gradient(135deg,#f4d69e,#b88748);
            font-weight:900;
            letter-spacing:1px;
            cursor:pointer;
            box-shadow:0 5px 15px #0005;
        }
        .ln-roll:active {transform:translateY(2px)}
        @media(max-width:600px) {
            .game-screen {padding:12px 7px}
            .ln-top {margin-bottom:15px}
            .ln-logo {font-size:20px}
            .ln-board-frame {padding:4px;border-radius:8px}
            .ln-players {padding:0 5px}
            .ln-match {font-size:9px}
            .ln-controls {gap:12px}
            .ln-roll {padding:13px 16px;font-size:11px}
            .ln-status {font-size:12px}
        }
    `;

    document.getElementById("long-nardi-canvas-style")?.remove();
    document.head.appendChild(style);
    document.body.replaceChildren(screen);

    document.getElementById("back-menu").onclick = () => location.reload();

    const canvas = document.getElementById("nardi-canvas");
    const ctx = canvas.getContext("2d");

    const W = 1200;
    const H = 760;
    canvas.width = W * 2;
    canvas.height = H * 2;
    ctx.scale(2, 2);

    const board = Array.from({length:24}, () => ({
        white:0, black:0
    }));

    board[11].white = 15;
    board[23].black = 15;

    function roundedRect(x,y,w,h,r) {
        ctx.beginPath();
        ctx.roundRect(x,y,w,h,r);
    }

    function woodTexture(x,y,w,h) {
        const g = ctx.createLinearGradient(x,y,x+w,y+h);
        g.addColorStop(0,"#9c6135");
        g.addColorStop(.25,"#61351e");
        g.addColorStop(.55,"#a36b3e");
        g.addColorStop(1,"#4a2819");
        ctx.fillStyle = g;
        ctx.fillRect(x,y,w,h);

        for(let i=0;i<45;i++) {
            const yy=y+(i/45)*h;
            ctx.strokeStyle=i%2===0?"#e5b47a18":"#160a071c";
            ctx.lineWidth=1;
            ctx.beginPath();
            ctx.moveTo(x,yy);
            ctx.bezierCurveTo(
                x+w*.3,yy-8,
                x+w*.7,yy+8,
                x+w,yy
            );
            ctx.stroke();
        }
    }

    function drawChecker(x,y,r,color) {
        ctx.save();

        ctx.shadowColor="#000b";
        ctx.shadowBlur=9;
        ctx.shadowOffsetY=5;

        const gradient=ctx.createRadialGradient(
            x-r*.35,y-r*.4,2,
            x,y,r*1.2
        );

        if(color==="white") {
            gradient.addColorStop(0,"#fff9e8");
            gradient.addColorStop(.55,"#e8d8b8");
            gradient.addColorStop(1,"#9f8966");
        } else {
            gradient.addColorStop(0,"#77766d");
            gradient.addColorStop(.45,"#292a27");
            gradient.addColorStop(1,"#080908");
        }

        ctx.fillStyle=gradient;
        ctx.beginPath();
        ctx.arc(x,y,r,0,Math.PI*2);
        ctx.fill();

        ctx.shadowColor="transparent";
        ctx.lineWidth=2;
        ctx.strokeStyle=color==="white"?"#fff1cf":"#99978a";
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(x,y,r*.72,0,Math.PI*2);
        ctx.strokeStyle=color==="white"?"#ffffff88":"#ffffff30";
        ctx.lineWidth=1.5;
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(x-r*.2,y-r*.25,r*.35,Math.PI,Math.PI*1.8);
        ctx.strokeStyle=color==="white"?"#ffffffaa":"#ffffff45";
        ctx.lineWidth=2;
        ctx.stroke();

        ctx.restore();
    }

    function drawTriangle(x,top,width,height,color,up) {
        const g=ctx.createLinearGradient(x,top,x+width,top+height);
        g.addColorStop(0,color);
        g.addColorStop(1,color==="#762f28"?"#3b1716":"#172e2a");

        ctx.fillStyle=g;
        ctx.beginPath();

        if(up) {
            ctx.moveTo(x,top+height);
            ctx.lineTo(x+width/2,top);
            ctx.lineTo(x+width,top+height);
        } else {
            ctx.moveTo(x,top);
            ctx.lineTo(x+width/2,top+height);
            ctx.lineTo(x+width,top);
        }

        ctx.closePath();
        ctx.fill();

        ctx.strokeStyle="#e3bd8060";
        ctx.lineWidth=1;
        ctx.stroke();
    }

    function pointX(i) {
        const boardX=36;
        const pointW=88;
        const barW=48;
        return boardX+i*pointW+(i>=6?barW:0);
    }

    function drawBoard() {
        ctx.clearRect(0,0,W,H);

        // Внешняя деревянная рама
        ctx.save();
        ctx.shadowColor="#000b";
        ctx.shadowBlur=25;
        roundedRect(22,22,1156,716,17);
        ctx.fillStyle="#452516";
        ctx.fill();
        ctx.restore();

        woodTexture(22,22,1156,716);

        // Внутренняя поверхность
        roundedRect(45,45,1110,670,7);
        ctx.fillStyle="#d2b17b";
        ctx.fill();

        const felt=ctx.createLinearGradient(45,45,1155,715);
        felt.addColorStop(0,"#d8bd8e");
        felt.addColorStop(.5,"#b99563");
        felt.addColorStop(1,"#d5b887");

        roundedRect(55,55,1090,650,5);
        ctx.fillStyle=felt;
        ctx.fill();

        // Центральная планка
        const barX=576;
        woodTexture(barX,60,48,640);

        // Разделение верхней и нижней половины
        ctx.strokeStyle="#704322";
        ctx.lineWidth=2;
        ctx.beginPath();
        ctx.moveTo(60,380);
        ctx.lineTo(1140,380);
        ctx.stroke();

        // Игровые пункты
        for(let i=0;i<12;i++) {
            const x=pointX(i);
            const color=i%2===0?"#762f28":"#263d35";

            drawTriangle(x,68,88,270,color,false);
            drawTriangle(x,422,88,270,color,true);
        }

        // Тонкие декоративные линии доски
        ctx.strokeStyle="#f3d8a070";
        ctx.lineWidth=2;
        ctx.strokeRect(58,58,1084,644);

        // Шашки
        for(let i=0;i<24;i++) {
            const p=board[i];
            const isTop=i<12;
            const col=isTop?i:i-12;
            const x=pointX(col)+44;
            const color=p.white>0?"white":p.black>0?"black":null;
            if(!color) continue;

            const count=p[color];
            const shown=Math.min(count,10);
            const r=29;
            const step=23;

            for(let j=0;j<shown;j++) {
                const y=isTop
                    ? 85+r+j*step
                    : 675-r-j*step;

                drawChecker(x,y,r,color);
            }

            if(count>shown) {
                ctx.fillStyle=color==="white"?"#342719":"#fff";
                ctx.font="bold 17px Arial";
                ctx.textAlign="center";
                ctx.textBaseline="middle";
                ctx.fillText(count,x,isTop?105:655);
            }
        }

        // Центральный декор
        ctx.fillStyle="#d6b47d";
        ctx.font="bold 13px Arial";
        ctx.textAlign="center";
        ctx.fillText("LONG NARDI",600,390);
    }

    function diceHTML(value) {
        const patterns={
            1:[5],
            2:[1,9],
            3:[1,5,9],
            4:[1,3,7,9],
            5:[1,3,5,7,9],
            6:[1,3,4,6,7,9]
        };

        return Array.from({length:9},(_,i)=>`
            <span style="
                width:7px;height:7px;border-radius:50%;
                background:${patterns[value].includes(i+1)?"#302015":"transparent"};
            "></span>
        `).join("");
    }

    document.getElementById("roll-button").onclick=()=>{
        const first=Math.floor(Math.random()*6)+1;
        const second=Math.floor(Math.random()*6)+1;

        const diceArea=document.getElementById("dice-area");

        diceArea.innerHTML=[first,second].map(value=>`
            <div class="ln-die" style="
                display:grid;
                grid-template-columns:repeat(3,1fr);
                grid-template-rows:repeat(3,1fr);
                padding:7px;
                box-sizing:border-box;
                gap:2px;
            ">${diceHTML(value)}</div>
        `).join("");

        document.getElementById("game-status").textContent=
            `Выпало ${first} и ${second}`;

        document.querySelector(".ln-hint").textContent=
            first===second?"Дубль! Четыре одинаковых хода":"Ваш бросок";
    };

    drawBoard();
}
