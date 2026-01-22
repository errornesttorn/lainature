
<script>

    import HomePage from '../../HomePage.svelte';
    import { onMount } from 'svelte';
    import { post_get } from '$lib/api';
    import { page } from '$app/stores';
    

    let activity = $state({type: 'post'});

    async function loadTheUser() {
        activity.post = await post_get($page.params.slug);
    }

    onMount(async () => {
        loadTheUser();
    });

</script>

{#if activity.post}
    {#key activity.post}
        <HomePage activity={activity} />
    {/key}
{:else}
    {$page.params.slug}
{/if}
