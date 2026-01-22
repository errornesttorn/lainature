
<script>
    import { session } from "$lib/stores/session";
    import { reason_for_log_out } from "$lib/stores/session";
    import { login } from '$lib/api';
    import { base } from '$app/paths';
	import icon_discord from '$lib/assets/discord.png';
	import icon_roblox from '$lib/assets/roblox.png';
	import icon_paypal from '$lib/assets/paypal.png';

    let user_handle = '';
    let password = '';
    let error = '';

    async function handleLogin() {

        error = await login(user_handle, password);

    }

</script>

<!-- <style>
    .container {
        max-width: 768px;
        margin: 0 auto;         /* center horizontally */
        padding: 1rem;          /* optional: inner padding */
    }
</style>

<div class="container">
    <h1>Welcome to Login</h1>

    {#if $reason_for_log_out != null}
        {$reason_for_log_out}
        <br/>
        <br/>
    {/if}

    Put your user_handle here:<br/>
    <textarea maxlength="20" bind:value={user_handle} placeholder="user_handle..."></textarea><br/>
    Put your password here:<br/>
    <textarea bind:value={password} placeholder="password..."></textarea><br/>

    {#if $session != null}
        <p>Already logged in. What are you doing here?</p>
    {:else}
        <button on:click={handleLogin}>
            Log in
        </button>
    {/if}
    {#if error}
        <br/>
        {error}
    {/if}

    <br/>
    <br/>
    Want to register?<br/>
    <a href="{base}/register">Register</a>
</div> -->

<div class="flex flex-col items-center">
    <div class="flex flex-col w-full max-w-3xl gap-2 p-8">
        <div class="text-xl self-center">Log in</div>
        {#if $reason_for_log_out != null}
            {$reason_for_log_out}
        {/if}
        <div>Put your handle here:</div>
        <input type="text" rows="1" class="resize-none text-base w-full rounded-md border-1 border-gray-500 p-2" maxlength="20" bind:value={user_handle} placeholder="handle..."/>
        <div>Put your password here:</div>
        <input type="password" rows="1" class="resize-none text-base w-full rounded-md border-1 border-gray-500 p-2" bind:value={password} placeholder="password..."/>

        {#if error}
            <div class="text-red-500">Error: {error}</div>
        {/if}

        {#if $session != null}
            <p>Already logged in. What are you doing here?</p>
        {:else}
            <button class="bg-blue-400 hover:bg-blue-300 hover:transition duration-150 rounded-md p-4" onclick={handleLogin}>
                Log in
            </button>
        {/if}
        <div class="self-center">or</div>

        <!-- <a class="flex flex-row bg-[#5865F2] hover:bg-[#7983F5] hover:transition duration-150 rounded-md p-4 gap-2" href="https://discord.com/oauth2/authorize?client_id=1395845473641955388&response_type=code&redirect_uri=https%3A%2F%2Fdeloreg.pl%2Flainature%2Fregister%2Fdiscord&scope=identify">
            <img style="width: 24px; height: 24px;" src="{icon_discord}" alt="Discord"/>Log in with your Discord account
        </a> -->
        
        <a class="flex flex-row bg-gray-300 hover:bg-gray-500 hover:transition duration-150 rounded-md p-4 gap-2" href="https://apis.roblox.com/oauth/v1/authorize?client_id=6359505556705386292&response_type=code&redirect_uri=https%3A%2F%2Fdeloreg.pl%2Flainature%2Fregister%2Froblox&scope=openid%20profile">
            <img style="width: 24px; height: 24px;" src="{icon_roblox}" alt="Discord"/>Log in with your Roblox account
        </a>

        <a class="flex flex-row bg-blue-400 hover:bg-blue-600 hover:transition duration-150 rounded-md p-4 gap-2" href="https://www.paypal.com/connect/?flowEntry=static&client_id=ASdBiwiFJXcx2R_lCrGDKisHvn2TQJ_1jqgPMUKg3hc3J6rvrRjgkqrxXByx4jMC9eUJ53YI8j-CDIIn&response_type=code&redirect_uri=https%3A%2F%2Fdeloreg.pl%2Flainature%2Fregister%2Fpaypal&scope=openid%20profile%20https%3A%2F%2Furi.paypal.com%2Fservices%2Fpaypalattributes">
            <img style="width: 24px; height: 24px;" src="{icon_paypal}" alt="Discord"/>Log in with your PayPal account
        </a>
        
        <div>New to the platform? <a class="text-blue-500" href="{base}/register">Register here</a></div>
        
        <div class="flex flex-row self-center items-center gap-1 text-gray-400 text-sm"> <a target="_blank" href="{base}/privacy">Privacy Policy</a> • <a target="_blank" href="{base}/terms">Terms of service</a> </div>

    </div>
</div>
