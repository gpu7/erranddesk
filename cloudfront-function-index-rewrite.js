// CloudFront Function for erranddesk.com, runtime: cloudfront-js-2.0
// Uses only features listed for runtime 2.0 (const/let, for, for-in, endsWith, includes; no for...of).
// Event: VIEWER REQUEST on the distribution's Default (*) behavior.
// 1) Redirects retired city URLs (and www) to the hub page with a 301, keeping the query string.
// 2) Redirects www.erranddesk.com -> https://erranddesk.com (301), keeping path and query string.
// 3) Redirects duplicate folder URLs to the canonical trailing-slash URL with one 301, keeping the query string:
//    "/guides/fax-prices/index.html" -> "/guides/fax-prices/" and "/guides/fax-prices" -> "/guides/fax-prices/".
//    A www request for a non-canonical path goes straight to the canonical apex URL in one hop.
// 4) Serves folder URLs from S3: "/guides/fax-prices/" -> "/guides/fax-prices/index.html".
//    Files with a dot in the last segment (assets, sitemap.xml, robots.txt) are passed through untouched.
const APEX = 'erranddesk.com';

const PATH_REDIRECTS = {
  '/gresham/': '/portland/',
  '/pearl-city/': '/honolulu/',
  '/waipahu/': '/honolulu/',
  '/east-honolulu/': '/honolulu/',
  '/edmond/': '/oklahoma-city/',
  '/newark/': '/wilmington/',
  '/middletown/': '/wilmington/',
  '/lakewood/': '/arvada/',
  '/auburn/': '/lewiston/',
  '/biloxi/': '/gulfport/'
};

function redirectKey(uri) {
  let p = uri;
  if (p.endsWith('/index.html')) {
    p = p.substring(0, p.length - 'index.html'.length);
  } else if (!p.endsWith('/') && !p.split('/').pop().includes('.')) {
    p = p + '/';
  }
  return p;
}

function buildQuery(qs) {
  const parts = [];
  for (const key in qs) {
    const p = qs[key];
    if (p.multiValue) {
      for (let i = 0; i < p.multiValue.length; i++) {
        const mv = p.multiValue[i];
        parts.push(mv.value === '' ? key : key + '=' + mv.value);
      }
    } else {
      parts.push(p.value === '' ? key : key + '=' + p.value);
    }
  }
  return parts.length ? '?' + parts.join('&') : '';
}

// Returns the canonical URL path: a trailing slash on folder URLs and no "index.html" suffix.
// Paths whose last segment has a dot (files) are returned unchanged.
function canonicalPath(uri) {
  if (uri.endsWith('/index.html')) {
    return uri.substring(0, uri.length - 'index.html'.length);
  }
  if (!uri.endsWith('/') && !uri.split('/').pop().includes('.')) {
    return uri + '/';
  }
  return uri;
}

function permanent(location) {
  return {
    statusCode: 301,
    statusDescription: 'Moved Permanently',
    headers: { location: { value: location } }
  };
}

function handler(event) {
  const request = event.request;
  const host = request.headers.host ? request.headers.host.value.toLowerCase() : '';
  const query = buildQuery(request.querystring);

  const dest = PATH_REDIRECTS[redirectKey(request.uri)];
  if (dest) {
    return permanent('https://' + APEX + dest + query);
  }

  const canonical = canonicalPath(request.uri);
  if (host === 'www.' + APEX || canonical !== request.uri) {
    return permanent('https://' + APEX + canonical + query);
  }

  // canonical === request.uri here: either a folder URL ending in "/" or a file.
  if (request.uri.endsWith('/')) {
    request.uri = request.uri + 'index.html';
  }
  return request;
}
