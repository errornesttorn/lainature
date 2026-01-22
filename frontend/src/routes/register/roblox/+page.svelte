
<script>

    import { session } from '$lib/stores/session';
    import { reason_for_log_out } from "$lib/stores/session";
    import { goto } from '$app/navigation';
    import { base } from '$app/paths';
    import { onMount } from 'svelte';
    import { oauth2_roblox } from '$lib/api';
    import Register from '../+page.svelte';

    let user_data = $state({});
    let roblox_code = $state();
    
    onMount(async () => {
        const dummy_url = new URL(`https://example.com${window.location.search}`);
        roblox_code = dummy_url.searchParams.get('code');
        const response = await oauth2_roblox(roblox_code);
        user_data = await response.json();
        if (user_data.token) {
            reason_for_log_out.set(null);
            session.set(user_data.token); // Set token globally
            goto(base + "/");
        }
        history.pushState(null, '', base+`/register`);
    });

</script>

{#if user_data.user_handle}
    {#key user_data.user_handle}
        <Register register_source="roblox" starting_user_handle={user_data.user_handle} starting_username={user_data.username} starting_avatar_url={user_data.avatar_url} encripted_roblox_token={user_data.encripted_roblox_token}/>
    {/key}
{:else}
    Loading
{/if}
