
<script>

    import HomePage from '../HomePage.svelte';
    import { page } from '$app/stores';
    
    let query = $page.url.searchParams.get('q');
    let activity = $state({type: 'search', query_init: query});

</script>

<HomePage activity={activity} />
