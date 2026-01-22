
<script>

    import { base } from '$app/paths';

    const { activity_stack, post }  = $props();

    let loaded = $state(false);

    function handleImageClick() {
        history.pushState(null, '', base+`/p/${post.post_handle}`);
        activity_stack.push({type: 'post', post: post});
    }

    // ─── CLICK-VS-DRAG HELPERS ──────────────────────────────
	const THRESHOLD = 6;          // px – tweak to taste
	let downX = 0, downY = 0;     // where the pointer went down

	function onPointerDown(e) {
		downX = e.clientX;
		downY = e.clientY;
	}

	function onPointerUp(e) {
		// how far did we travel?
		const dx = Math.abs(e.clientX - downX);
		const dy = Math.abs(e.clientY - downY);

		// treat as a real click only if the pointer hardly moved
		if (dx < THRESHOLD && dy < THRESHOLD) {
			handleImageClick();
		}
		// else: user was dragging → do nothing
	}
</script>

<style>

    .low {
        width: 100%;
        aspect-ratio: 1 / 1;
        object-fit: contain;
        display: block;
    }

    .high {
        position: absolute;
        top: 0;
        left: 0;
        opacity: 0;
        height: 10px;
        width: 10px;
    }
    .high.loaded {
        position: relative;
        height: 100%;
        width: 100%;
        aspect-ratio: 1 / 1;
        object-fit: contain;
        display: block;
        opacity: 1;
    }

    .low:hover,
    .high:hover {
        transition: .1s ease;
        border-radius: 10%;
    }
</style>

{#if !loaded}
	<img
        src="data:image/webp;base64,{post.binary_data}"
        alt="Preview"
        class="low"
        onpointerdown={onPointerDown}
		onpointerup={onPointerUp}
        draggable="false"
    />
{/if}


<img
    src={post.photo_url}
    alt="Full"
    class:loaded
    class="high"
    onload={() => (loaded = true)}
    loading="lazy"
    onpointerdown={onPointerDown}
	onpointerup={onPointerUp}
    draggable="false"
/>
