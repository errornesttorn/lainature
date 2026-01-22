
<script>

    import { session } from '$lib/stores/session';
    import { reason_for_log_out } from "$lib/stores/session";
    import { goto } from '$app/navigation';
    import { base } from '$app/paths';
    import { onMount } from 'svelte';
    import { oauth2_paypal } from '$lib/api';
    import Register from '../+page.svelte';

    let user_data = $state({});
    let paypal_code = $state();
    
    onMount(async () => {
        const dummy_url = new URL(`https://example.com${window.location.search}`);
        paypal_code = dummy_url.searchParams.get('code');
        const response = await oauth2_paypal(paypal_code);
        user_data = await response.json();
        if (user_data.token) {
            reason_for_log_out.set(null);
            session.set(user_data.token); // Set token globally
            goto(base + "/");
        }
        history.pushState(null, '', base+`/register`);
    });

</script>

{#if user_data.username}
    {#key user_data.username}
        <Register register_source="paypal" starting_username={user_data.username} encripted_paypal_token={user_data.encripted_paypal_token}/>
    {/key}
{:else}
    Loading
{/if}
