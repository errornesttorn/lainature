
<script>
    let { binary_data } = $props();
</script>

<style>
    .thumbnail {
        width: 64px;
        height: 64px;
        border-radius: 50%;
        object-fit: cover;
        user-select: none;
    }
</style>

<img class='thumbnail' src="data:image/webp;base64,{binary_data}" alt="User thumbnail">
