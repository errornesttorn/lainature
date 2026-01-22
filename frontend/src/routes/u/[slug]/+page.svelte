
<script>

    import HomePage from '../../HomePage.svelte';
    import { onMount } from 'svelte';
    import { user_get } from '$lib/api';
    import { page } from '$app/stores';
    

    let activity = $state({type: 'user_posts'});

    async function loadTheUser() {
        activity.user = await user_get($page.params.slug);
    }

    onMount(async () => {
        loadTheUser();
    });

</script>

{#if activity.user}
    {#key activity.user}
        <HomePage activity={activity} />
    {/key}
{:else}
    {$page.params.slug}
{/if}
