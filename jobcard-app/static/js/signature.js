document.addEventListener('DOMContentLoaded', () => {
    const canvas = document.getElementById('signature-pad');
    const hidden = document.getElementById('signature_data');
    const clearButton = document.getElementById('clear-signature');

    if (!canvas || !hidden) return;

    const ctx = canvas.getContext('2d');
    let drawing = false;
    let lastPoint = null;

    const resizeCanvas = () => {
        const rect = canvas.getBoundingClientRect();
        const ratio = window.devicePixelRatio || 1;

        canvas.width = Math.round(rect.width * ratio);
        canvas.height = Math.round(rect.height * ratio);

        ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.lineWidth = 2.2;
        ctx.strokeStyle = '#111827';
    };

    const getPoint = (event) => {
        const rect = canvas.getBoundingClientRect();
        const source = event.touches ? event.touches[0] : event;

        return {
            x: source.clientX - rect.left,
            y: source.clientY - rect.top
        };
    };

    const startStroke = (event) => {
        event.preventDefault();
        drawing = true;
        lastPoint = getPoint(event);
        ctx.beginPath();
        ctx.moveTo(lastPoint.x, lastPoint.y);
    };

    const continueStroke = (event) => {
        if (!drawing) return;
        event.preventDefault();

        const point = getPoint(event);
        const midX = (lastPoint.x + point.x) / 2;
        const midY = (lastPoint.y + point.y) / 2;

        ctx.quadraticCurveTo(lastPoint.x, lastPoint.y, midX, midY);
        ctx.stroke();

        lastPoint = point;
    };

    const endStroke = () => {
        if (!drawing) return;
        drawing = false;
        lastPoint = null;
        hidden.value = canvas.toDataURL('image/png');
    };

    const clearSignature = () => {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        hidden.value = '';
    };

    resizeCanvas();

    canvas.addEventListener('pointerdown', startStroke);
    canvas.addEventListener('pointermove', continueStroke);
    canvas.addEventListener('pointerup', endStroke);
    canvas.addEventListener('pointerleave', endStroke);
    canvas.addEventListener('pointercancel', endStroke);
    canvas.style.touchAction = 'none';

    clearButton?.addEventListener('click', clearSignature);
    window.addEventListener('resize', resizeCanvas);
});