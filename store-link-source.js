const visitorSource = new URLSearchParams(location.search).get('utm_source');

if (visitorSource) {
    for (const appStoreLink of document.querySelectorAll('a[href*="apps.apple.com/"][href*="pt=128590278"]')) {
        const campaignLink = new URL(appStoreLink.href);
        const siteSection = campaignLink.searchParams.get('ct').replace(/^web-/, '');
        const shortSource = visitorSource.slice(0, 30 - siteSection.length - 1);
        campaignLink.searchParams.set('ct', `${shortSource}-${siteSection}`);
        appStoreLink.href = campaignLink;
    }

    for (const trackedLink of document.querySelectorAll('[data-goatcounter-click]')) {
        trackedLink.dataset.goatcounterReferrer = visitorSource;
    }
}
