// game.js - Chrono Dominion Client Game Engine

let selectedUnit = null;
let activeSummonType = null;
let activeTimelineAction = null;
let queuedActions = [];
let futureVisionData = null;

// Audio context (optional simulation)
function playSound(type) {
    // Basic retro game sounds using Web Audio API
    try {
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.connect(gain);
        gain.connect(ctx.destination);
        
        if (type === 'select') {
            osc.frequency.setValueAtTime(600, ctx.currentTime);
            osc.frequency.exponentialRampToValueAtTime(800, ctx.currentTime + 0.1);
            gain.gain.setValueAtTime(0.05, ctx.currentTime);
            osc.start();
            osc.stop(ctx.currentTime + 0.1);
        } else if (type === 'move') {
            osc.type = 'triangle';
            osc.frequency.setValueAtTime(300, ctx.currentTime);
            osc.frequency.exponentialRampToValueAtTime(150, ctx.currentTime + 0.2);
            gain.gain.setValueAtTime(0.08, ctx.currentTime);
            osc.start();
            osc.stop(ctx.currentTime + 0.2);
        } else if (type === 'attack') {
            osc.type = 'sawtooth';
            osc.frequency.setValueAtTime(100, ctx.currentTime);
            osc.frequency.exponentialRampToValueAtTime(50, ctx.currentTime + 0.3);
            gain.gain.setValueAtTime(0.1, ctx.currentTime);
            osc.start();
            osc.stop(ctx.currentTime + 0.3);
        } else if (type === 'timeline') {
            osc.frequency.setValueAtTime(200, ctx.currentTime);
            osc.frequency.linearRampToValueAtTime(1200, ctx.currentTime + 0.5);
            gain.gain.setValueAtTime(0.05, ctx.currentTime);
            osc.start();
            osc.stop(ctx.currentTime + 0.5);
        }
    } catch(e) {}
}

document.addEventListener("DOMContentLoaded", () => {
    initGameSocket();
    renderBoardHighlights();
});

function initGameSocket() {
    if (typeof socket !== 'undefined' && gameId) {
        socket.emit('join_game_room', { game_id: gameId });
        
        socket.on('turn_update', (data) => {
            if (data.game_id === gameId) {
                // Refresh turn data
                location.reload();
            }
        });
    }
}

// Select a tile on the map
function handleTileClick(x, y, terrain, structure) {
    playSound('select');
    
    // Check if we are selecting a destination for movement
    const targetTileDiv = document.querySelector(`.map-tile[data-x="${x}"][data-y="${y}"]`);
    
    if (targetTileDiv.classList.contains('tile-highlight-move')) {
        queueMove(selectedUnit.id, x, y);
        clearHighlights();
        return;
    }
    
    // Check if we are selecting a target for attack
    if (targetTileDiv.classList.contains('tile-highlight-attack')) {
        const targetUnit = getUnitAt(x, y);
        if (targetUnit) {
            queueAttack(selectedUnit.id, targetUnit.id);
        }
        clearHighlights();
        return;
    }
    
    // Check if we are selecting a tile to summon
    if (activeSummonType) {
        queueSummon(activeSummonType, x, y);
        resetSummonMode();
        return;
    }
    
    // Check if we are selecting a target for Temporal Strike
    if (activeTimelineAction === 'temporal_strike') {
        queueTemporalStrike(x, y);
        resetTimelineMode();
        return;
    }

    // Default inspection
    inspectTile(x, y, terrain, structure);
}

// Inspect details of a tile
function inspectTile(x, y, terrain, structure) {
    const unit = getUnitAt(x, y);
    const detailsDiv = document.getElementById('inspect-details');
    
    let html = `<h4>Coordinate (${x}, ${y})</h4>`;
    html += `<p><strong>Terrain:</strong> ${terrain.toUpperCase()}</p>`;
    if (structure) {
        html += `<p><strong>Structure:</strong> ${structure.replace('_', ' ').toUpperCase()}</p>`;
    }
    
    if (unit) {
        html += `<div style="margin-top: 10px; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 8px;">`;
        html += `<h5>${unit.type.toUpperCase()}</h5>`;
        html += `<p><strong>HP:</strong> ${unit.hp} / ${unit.max_hp}</p>`;
        html += `<p><strong>Attack:</strong> ${unit.attack}</p>`;
        html += `<p><strong>Defense:</strong> ${unit.defense}</p>`;
        html += `<p><strong>Move:</strong> ${unit.move} | <strong>Range:</strong> ${unit.range}</p>`;
        html += `</div>`;
        
        // If it's our unit, select it
        if (unit.owner_id == userId && !unit.has_moved && isActivePlayer) {
            selectedUnit = unit;
            highlightMovementOptions(unit);
        }
    } else {
        selectedUnit = null;
        clearHighlights();
    }
    
    detailsDiv.innerHTML = html;
}

// Clear grid highlights
function clearHighlights() {
    document.querySelectorAll('.map-tile').forEach(div => {
        div.classList.remove('tile-highlight-move');
        div.classList.remove('tile-highlight-attack');
    });
}

// Get unit data from global units array (injected in template)
function getUnitAt(x, y) {
    return gameUnits.find(u => u.x === x && u.y === y);
}

// Highlight valid tiles for movement and attack
function highlightMovementOptions(unit) {
    clearHighlights();
    
    // Highlight moves based on Manhattan Distance
    gameGrid.forEach(tile => {
        const dist = Math.abs(tile.x - unit.x) + Math.abs(tile.y - unit.y);
        
        // Movement Highlight
        if (dist > 0 && dist <= unit.move) {
            const hasUnit = getUnitAt(tile.x, tile.y);
            const isWater = tile.terrain === 'water' && unit.type !== 'airship';
            
            if (!hasUnit && !isWater) {
                const div = document.querySelector(`.map-tile[data-x="${tile.x}"][data-y="${tile.y}"]`);
                if (div) div.classList.add('tile-highlight-move');
            }
        }
        
        // Attack Highlight
        if (dist > 0 && dist <= unit.range) {
            const oppUnit = getUnitAt(tile.x, tile.y);
            if (oppUnit && oppUnit.owner_id != userId) {
                const div = document.querySelector(`.map-tile[data-x="${tile.x}"][data-y="${tile.y}"]`);
                if (div) div.classList.add('tile-highlight-attack');
            }
        }
    });
}

// Queue Actions
function queueMove(unitId, x, y) {
    playSound('move');
    queuedActions.push({ type: 'move', unit_id: unitId, x: x, y: y });
    logClientAction(`Queue: Move Unit ${unitId} to (${x}, ${y})`);
    updateActionQueueList();
}

function queueAttack(unitId, targetId) {
    playSound('attack');
    queuedActions.push({ type: 'attack', unit_id: unitId, target_id: targetId });
    logClientAction(`Queue: Unit ${unitId} attacks ${targetId}`);
    updateActionQueueList();
}

function selectSummon(unitType) {
    if (!isActivePlayer) return;
    activeSummonType = unitType;
    clearHighlights();
    logClientAction(`Select tile to summon ${unitType}...`);
    
    // Highlight eligible summon zones (adjacent to owned structures)
    gameGrid.forEach(tile => {
        const isWater = tile.terrain === 'water' && unitType !== 'airship';
        const hasUnit = getUnitAt(tile.x, tile.y);
        
        if (!hasUnit && !isWater) {
            // Check adjacency to HQ or cities owned by player
            const ownedStructures = gameGrid.filter(t => 
                (t.structure === 'hq' && userId == p1Id && t.x === 0 && t.y === 0) || 
                (t.structure === 'hq' && userId != p1Id && t.x === 7 && t.y === 7) ||
                (t.structure_owner == userId)
            );
            
            let adjacent = false;
            for (let struct of ownedStructures) {
                if (Math.abs(struct.x - tile.x) + Math.abs(struct.y - tile.y) <= 1) {
                    adjacent = true;
                    break;
                }
            }
            
            if (adjacent) {
                const div = document.querySelector(`.map-tile[data-x="${tile.x}"][data-y="${tile.y}"]`);
                if (div) div.classList.add('tile-highlight-move');
            }
        }
    });
}

function queueSummon(unitType, x, y) {
    queuedActions.push({ type: 'summon', unit_type: unitType, x: x, y: y });
    logClientAction(`Queue: Summon ${unitType} at (${x}, ${y})`);
    updateActionQueueList();
}

function resetSummonMode() {
    activeSummonType = null;
    clearHighlights();
}

function queueResearch(branch) {
    if (!isActivePlayer) return;
    queuedActions.push({ type: 'research', branch: branch });
    logClientAction(`Queue: Research ${branch}`);
    updateActionQueueList();
}

// Timeline Actions
function selectTimelineAction(action) {
    if (!isActivePlayer) return;
    playSound('timeline');
    
    if (action === 'rewind') {
        queuedActions.push({ type: 'timeline', action: 'rewind' });
        logClientAction(`Queue: Rewind Timeline (1 Crystal)`);
        updateActionQueueList();
    } else if (action === 'split') {
        queuedActions.push({ type: 'timeline', action: 'split' });
        logClientAction(`Queue: Timeline Split (2 Crystals)`);
        updateActionQueueList();
    } else if (action === 'future_vision') {
        queuedActions.push({ type: 'timeline', action: 'future_vision' });
        logClientAction(`Queue: Future Vision (1 Crystal)`);
        updateActionQueueList();
    } else if (action === 'temporal_strike') {
        activeTimelineAction = 'temporal_strike';
        logClientAction("Click a tile to fire Temporal Strike next turn...");
        // Highlight all tiles except water
        gameGrid.forEach(tile => {
            if (tile.terrain !== 'water') {
                const div = document.querySelector(`.map-tile[data-x="${tile.x}"][data-y="${tile.y}"]`);
                if (div) div.classList.add('tile-highlight-attack');
            }
        });
    }
}

function queueTemporalStrike(x, y) {
    queuedActions.push({ type: 'timeline', action: 'temporal_strike', x: x, y: y });
    logClientAction(`Queue: Temporal Strike at (${x}, ${y})`);
    updateActionQueueList();
}

function resetTimelineMode() {
    activeTimelineAction = null;
    clearHighlights();
}

function queueRestoreBranch(branchIdx) {
    if (!isActivePlayer) return;
    queuedActions.push({ type: 'timeline', action: 'restore_branch', branch_index: branchIdx });
    logClientAction(`Queue: Restore Timeline Branch #${branchIdx + 1}`);
    updateActionQueueList();
}

// Send Actions to Backend
function submitTurn() {
    if (!isActivePlayer || queuedActions.length === 0) return;
    
    fetch(`/game/${gameId}/action`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({ actions: queuedActions })
    })
    .then(res => res.json())
    .then(data => {
        if (data.error) {
            alert(data.error);
        } else {
            // Handled by location reload on socket event or fallback
            location.reload();
        }
    })
    .catch(err => {
        console.error("Error submitting turn:", err);
    });
}

function clearQueue() {
    queuedActions = [];
    logClientAction("Queue cleared.");
    updateActionQueueList();
    clearHighlights();
}

// Client Side Action logs
function logClientAction(msg, isSuccess = true) {
    const logDiv = document.getElementById('game-action-log');
    if (!logDiv) return;
    
    const entry = document.createElement('div');
    entry.className = `log-entry ${isSuccess ? 'success' : 'warning'}`;
    entry.innerText = `[${new Date().toLocaleTimeString()}] ${msg}`;
    logDiv.appendChild(entry);
    logDiv.scrollTop = logDiv.scrollHeight;
}

function updateActionQueueList() {
    const queueList = document.getElementById('queued-actions-list');
    if (!queueList) return;
    
    if (queuedActions.length === 0) {
        queueList.innerHTML = `<li style="color: var(--text-muted);">No actions queued.</li>`;
        return;
    }
    
    queueList.innerHTML = queuedActions.map((act, index) => {
        let text = `${act.type.toUpperCase()}`;
        if (act.type === 'move') text += `: Unit ${act.unit_id} to (${act.x}, ${act.y})`;
        if (act.type === 'attack') text += `: Unit ${act.unit_id} targets ${act.target_id}`;
        if (act.type === 'summon') text += `: Spawn ${act.unit_type} at (${act.x}, ${act.y})`;
        if (act.type === 'research') text += `: Upgrade ${act.branch}`;
        if (act.type === 'timeline') text += `: ${act.action.toUpperCase()}`;
        
        return `<li style="margin-bottom: 5px;">
            ${text}
            <button class="btn btn-secondary btn-small" style="padding: 2px 6px; margin-left: 8px;" onclick="removeQueuedAction(${index})">X</button>
        </li>`;
    }).join('');
}

function removeQueuedAction(index) {
    queuedActions.splice(index, 1);
    updateActionQueueList();
}

// Twitter Integration
function tweetUpdate(text) {
    const cleanText = encodeURIComponent(`[Chrono Dominion] ${text} #ChronoDominion #IndieGame`);
    const tweetUrl = `https://twitter.com/intent/tweet?text=${cleanText}`;
    window.open(tweetUrl, '_blank', 'width=550,height=420');
}

function renderBoardHighlights() {
    // Check if future vision is active and paint predicted pathing
    if (timelineData && timelineData.future_vision) {
        const oppId = userId == p1Id ? p2Id : p1Id;
        const oppPredictions = timelineData.future_vision[oppId];
        
        if (oppPredictions) {
            oppPredictions.forEach(pred => {
                const div = document.querySelector(`.map-tile[data-x="${pred.x}"][data-y="${pred.y}"]`);
                if (div) {
                    div.style.boxShadow = "inset 0 0 10px rgba(234, 179, 8, 0.6)";
                    // Add small warning indicator
                    const warnSpan = document.createElement('span');
                    warnSpan.innerText = "⚠️";
                    warnSpan.style.position = "absolute";
                    warnSpan.style.top = "2px";
                    warnSpan.style.right = "2px";
                    warnSpan.style.fontSize = "0.7rem";
                    div.appendChild(warnSpan);
                }
            });
        }
    }
}
