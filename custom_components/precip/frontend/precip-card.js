function t(t,e,s,i){var r,a=arguments.length,n=a<3?e:null===i?i=Object.getOwnPropertyDescriptor(e,s):i;if("object"==typeof Reflect&&"function"==typeof Reflect.decorate)n=Reflect.decorate(t,e,s,i);else for(var o=t.length-1;o>=0;o--)(r=t[o])&&(n=(a<3?r(n):a>3?r(e,s,n):r(e,s))||n);return a>3&&n&&Object.defineProperty(e,s,n),n}"function"==typeof SuppressedError&&SuppressedError;const e=globalThis,s=e.ShadowRoot&&(void 0===e.ShadyCSS||e.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,i=Symbol(),r=new WeakMap;let a=class{constructor(t,e,s){if(this._$cssResult$=!0,s!==i)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o;const e=this.t;if(s&&void 0===t){const s=void 0!==e&&1===e.length;s&&(t=r.get(e)),void 0===t&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),s&&r.set(e,t))}return t}toString(){return this.cssText}};const n=(t,...e)=>{const s=1===t.length?t[0]:e.reduce((e,s,i)=>e+(t=>{if(!0===t._$cssResult$)return t.cssText;if("number"==typeof t)return t;throw Error("Value passed to 'css' function must be a 'css' function result: "+t+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(s)+t[i+1],t[0]);return new a(s,t,i)},o=s?t=>t:t=>t instanceof CSSStyleSheet?(t=>{let e="";for(const s of t.cssRules)e+=s.cssText;return(t=>new a("string"==typeof t?t:t+"",void 0,i))(e)})(t):t,{is:c,defineProperty:l,getOwnPropertyDescriptor:d,getOwnPropertyNames:p,getOwnPropertySymbols:h,getPrototypeOf:u}=Object,f=globalThis,g=f.trustedTypes,b=g?g.emptyScript:"",m=f.reactiveElementPolyfillSupport,v=(t,e)=>t,y={toAttribute(t,e){switch(e){case Boolean:t=t?b:null;break;case Object:case Array:t=null==t?t:JSON.stringify(t)}return t},fromAttribute(t,e){let s=t;switch(e){case Boolean:s=null!==t;break;case Number:s=null===t?null:Number(t);break;case Object:case Array:try{s=JSON.parse(t)}catch(t){s=null}}return s}},_=(t,e)=>!c(t,e),$={attribute:!0,type:String,converter:y,reflect:!1,useDefault:!1,hasChanged:_};Symbol.metadata??=Symbol("metadata"),f.litPropertyMetadata??=new WeakMap;let x=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=$){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){const s=Symbol(),i=this.getPropertyDescriptor(t,s,e);void 0!==i&&l(this.prototype,t,i)}}static getPropertyDescriptor(t,e,s){const{get:i,set:r}=d(this.prototype,t)??{get(){return this[e]},set(t){this[e]=t}};return{get:i,set(e){const a=i?.call(this);r?.call(this,e),this.requestUpdate(t,a,s)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??$}static _$Ei(){if(this.hasOwnProperty(v("elementProperties")))return;const t=u(this);t.finalize(),void 0!==t.l&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(v("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(v("properties"))){const t=this.properties,e=[...p(t),...h(t)];for(const s of e)this.createProperty(s,t[s])}const t=this[Symbol.metadata];if(null!==t){const e=litPropertyMetadata.get(t);if(void 0!==e)for(const[t,s]of e)this.elementProperties.set(t,s)}this._$Eh=new Map;for(const[t,e]of this.elementProperties){const s=this._$Eu(t,e);void 0!==s&&this._$Eh.set(s,t)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){const e=[];if(Array.isArray(t)){const s=new Set(t.flat(1/0).reverse());for(const t of s)e.unshift(o(t))}else void 0!==t&&e.push(o(t));return e}static _$Eu(t,e){const s=e.attribute;return!1===s?void 0:"string"==typeof s?s:"string"==typeof t?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),void 0!==this.renderRoot&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){const t=new Map,e=this.constructor.elementProperties;for(const s of e.keys())this.hasOwnProperty(s)&&(t.set(s,this[s]),delete this[s]);t.size>0&&(this._$Ep=t)}createRenderRoot(){const t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return((t,i)=>{if(s)t.adoptedStyleSheets=i.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(const s of i){const i=document.createElement("style"),r=e.litNonce;void 0!==r&&i.setAttribute("nonce",r),i.textContent=s.cssText,t.appendChild(i)}})(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,s){this._$AK(t,s)}_$ET(t,e){const s=this.constructor.elementProperties.get(t),i=this.constructor._$Eu(t,s);if(void 0!==i&&!0===s.reflect){const r=(void 0!==s.converter?.toAttribute?s.converter:y).toAttribute(e,s.type);this._$Em=t,null==r?this.removeAttribute(i):this.setAttribute(i,r),this._$Em=null}}_$AK(t,e){const s=this.constructor,i=s._$Eh.get(t);if(void 0!==i&&this._$Em!==i){const t=s.getPropertyOptions(i),r="function"==typeof t.converter?{fromAttribute:t.converter}:void 0!==t.converter?.fromAttribute?t.converter:y;this._$Em=i;const a=r.fromAttribute(e,t.type);this[i]=a??this._$Ej?.get(i)??a,this._$Em=null}}requestUpdate(t,e,s,i=!1,r){if(void 0!==t){const a=this.constructor;if(!1===i&&(r=this[t]),s??=a.getPropertyOptions(t),!((s.hasChanged??_)(r,e)||s.useDefault&&s.reflect&&r===this._$Ej?.get(t)&&!this.hasAttribute(a._$Eu(t,s))))return;this.C(t,e,s)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(t,e,{useDefault:s,reflect:i,wrapped:r},a){s&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,a??e??this[t]),!0!==r||void 0!==a)||(this._$AL.has(t)||(this.hasUpdated||s||(e=void 0),this._$AL.set(t,e)),!0===i&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(t){Promise.reject(t)}const t=this.scheduleUpdate();return null!=t&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(const[t,e]of this._$Ep)this[t]=e;this._$Ep=void 0}const t=this.constructor.elementProperties;if(t.size>0)for(const[e,s]of t){const{wrapped:t}=s,i=this[e];!0!==t||this._$AL.has(e)||void 0===i||this.C(e,void 0,s,i)}}let t=!1;const e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(e)):this._$EM()}catch(e){throw t=!1,this._$EM(),e}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM()}updated(t){}firstUpdated(t){}};x.elementStyles=[],x.shadowRootOptions={mode:"open"},x[v("elementProperties")]=new Map,x[v("finalized")]=new Map,m?.({ReactiveElement:x}),(f.reactiveElementVersions??=[]).push("2.1.2");const w=globalThis,A=t=>t,E=w.trustedTypes,k=E?E.createPolicy("lit-html",{createHTML:t=>t}):void 0,S="$lit$",C=`lit$${Math.random().toFixed(9).slice(2)}$`,z="?"+C,P=`<${z}>`,U=document,M=()=>U.createComment(""),T=t=>null===t||"object"!=typeof t&&"function"!=typeof t,N=Array.isArray,R="[ \t\n\f\r]",O=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,H=/-->/g,I=/>/g,j=RegExp(`>|${R}(?:([^\\s"'>=/]+)(${R}*=${R}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,"g"),B=/'/g,D=/"/g,L=/^(?:script|style|textarea|title)$/i,W=t=>(e,...s)=>({_$litType$:t,strings:e,values:s}),F=W(1),q=W(2),V=Symbol.for("lit-noChange"),Z=Symbol.for("lit-nothing"),K=new WeakMap,J=U.createTreeWalker(U,129);function G(t,e){if(!N(t)||!t.hasOwnProperty("raw"))throw Error("invalid template strings array");return void 0!==k?k.createHTML(e):e}const Q=(t,e)=>{const s=t.length-1,i=[];let r,a=2===e?"<svg>":3===e?"<math>":"",n=O;for(let e=0;e<s;e++){const s=t[e];let o,c,l=-1,d=0;for(;d<s.length&&(n.lastIndex=d,c=n.exec(s),null!==c);)d=n.lastIndex,n===O?"!--"===c[1]?n=H:void 0!==c[1]?n=I:void 0!==c[2]?(L.test(c[2])&&(r=RegExp("</"+c[2],"g")),n=j):void 0!==c[3]&&(n=j):n===j?">"===c[0]?(n=r??O,l=-1):void 0===c[1]?l=-2:(l=n.lastIndex-c[2].length,o=c[1],n=void 0===c[3]?j:'"'===c[3]?D:B):n===D||n===B?n=j:n===H||n===I?n=O:(n=j,r=void 0);const p=n===j&&t[e+1].startsWith("/>")?" ":"";a+=n===O?s+P:l>=0?(i.push(o),s.slice(0,l)+S+s.slice(l)+C+p):s+C+(-2===l?e:p)}return[G(t,a+(t[s]||"<?>")+(2===e?"</svg>":3===e?"</math>":"")),i]};class X{constructor({strings:t,_$litType$:e},s){let i;this.parts=[];let r=0,a=0;const n=t.length-1,o=this.parts,[c,l]=Q(t,e);if(this.el=X.createElement(c,s),J.currentNode=this.el.content,2===e||3===e){const t=this.el.content.firstChild;t.replaceWith(...t.childNodes)}for(;null!==(i=J.nextNode())&&o.length<n;){if(1===i.nodeType){if(i.hasAttributes())for(const t of i.getAttributeNames())if(t.endsWith(S)){const e=l[a++],s=i.getAttribute(t).split(C),n=/([.?@])?(.*)/.exec(e);o.push({type:1,index:r,name:n[2],strings:s,ctor:"."===n[1]?it:"?"===n[1]?rt:"@"===n[1]?at:st}),i.removeAttribute(t)}else t.startsWith(C)&&(o.push({type:6,index:r}),i.removeAttribute(t));if(L.test(i.tagName)){const t=i.textContent.split(C),e=t.length-1;if(e>0){i.textContent=E?E.emptyScript:"";for(let s=0;s<e;s++)i.append(t[s],M()),J.nextNode(),o.push({type:2,index:++r});i.append(t[e],M())}}}else if(8===i.nodeType)if(i.data===z)o.push({type:2,index:r});else{let t=-1;for(;-1!==(t=i.data.indexOf(C,t+1));)o.push({type:7,index:r}),t+=C.length-1}r++}}static createElement(t,e){const s=U.createElement("template");return s.innerHTML=t,s}}function Y(t,e,s=t,i){if(e===V)return e;let r=void 0!==i?s._$Co?.[i]:s._$Cl;const a=T(e)?void 0:e._$litDirective$;return r?.constructor!==a&&(r?._$AO?.(!1),void 0===a?r=void 0:(r=new a(t),r._$AT(t,s,i)),void 0!==i?(s._$Co??=[])[i]=r:s._$Cl=r),void 0!==r&&(e=Y(t,r._$AS(t,e.values),r,i)),e}class tt{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){const{el:{content:e},parts:s}=this._$AD,i=(t?.creationScope??U).importNode(e,!0);J.currentNode=i;let r=J.nextNode(),a=0,n=0,o=s[0];for(;void 0!==o;){if(a===o.index){let e;2===o.type?e=new et(r,r.nextSibling,this,t):1===o.type?e=new o.ctor(r,o.name,o.strings,this,t):6===o.type&&(e=new nt(r,this,t)),this._$AV.push(e),o=s[++n]}a!==o?.index&&(r=J.nextNode(),a++)}return J.currentNode=U,i}p(t){let e=0;for(const s of this._$AV)void 0!==s&&(void 0!==s.strings?(s._$AI(t,s,e),e+=s.strings.length-2):s._$AI(t[e])),e++}}class et{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,s,i){this.type=2,this._$AH=Z,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=s,this.options=i,this._$Cv=i?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode;const e=this._$AM;return void 0!==e&&11===t?.nodeType&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=Y(this,t,e),T(t)?t===Z||null==t||""===t?(this._$AH!==Z&&this._$AR(),this._$AH=Z):t!==this._$AH&&t!==V&&this._(t):void 0!==t._$litType$?this.$(t):void 0!==t.nodeType?this.T(t):(t=>N(t)||"function"==typeof t?.[Symbol.iterator])(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==Z&&T(this._$AH)?this._$AA.nextSibling.data=t:this.T(U.createTextNode(t)),this._$AH=t}$(t){const{values:e,_$litType$:s}=t,i="number"==typeof s?this._$AC(t):(void 0===s.el&&(s.el=X.createElement(G(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===i)this._$AH.p(e);else{const t=new tt(i,this),s=t.u(this.options);t.p(e),this.T(s),this._$AH=t}}_$AC(t){let e=K.get(t.strings);return void 0===e&&K.set(t.strings,e=new X(t)),e}k(t){N(this._$AH)||(this._$AH=[],this._$AR());const e=this._$AH;let s,i=0;for(const r of t)i===e.length?e.push(s=new et(this.O(M()),this.O(M()),this,this.options)):s=e[i],s._$AI(r),i++;i<e.length&&(this._$AR(s&&s._$AB.nextSibling,i),e.length=i)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){const e=A(t).nextSibling;A(t).remove(),t=e}}setConnected(t){void 0===this._$AM&&(this._$Cv=t,this._$AP?.(t))}}class st{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,s,i,r){this.type=1,this._$AH=Z,this._$AN=void 0,this.element=t,this.name=e,this._$AM=i,this.options=r,s.length>2||""!==s[0]||""!==s[1]?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=Z}_$AI(t,e=this,s,i){const r=this.strings;let a=!1;if(void 0===r)t=Y(this,t,e,0),a=!T(t)||t!==this._$AH&&t!==V,a&&(this._$AH=t);else{const i=t;let n,o;for(t=r[0],n=0;n<r.length-1;n++)o=Y(this,i[s+n],e,n),o===V&&(o=this._$AH[n]),a||=!T(o)||o!==this._$AH[n],o===Z?t=Z:t!==Z&&(t+=(o??"")+r[n+1]),this._$AH[n]=o}a&&!i&&this.j(t)}j(t){t===Z?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}}class it extends st{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===Z?void 0:t}}class rt extends st{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==Z)}}class at extends st{constructor(t,e,s,i,r){super(t,e,s,i,r),this.type=5}_$AI(t,e=this){if((t=Y(this,t,e,0)??Z)===V)return;const s=this._$AH,i=t===Z&&s!==Z||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,r=t!==Z&&(s===Z||i);i&&this.element.removeEventListener(this.name,this,s),r&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){"function"==typeof this._$AH?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}}class nt{constructor(t,e,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=s}get _$AU(){return this._$AM._$AU}_$AI(t){Y(this,t)}}const ot=w.litHtmlPolyfillSupport;ot?.(X,et),(w.litHtmlVersions??=[]).push("3.3.3");const ct=globalThis;class lt extends x{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){const t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){const e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=((t,e,s)=>{const i=s?.renderBefore??e;let r=i._$litPart$;if(void 0===r){const t=s?.renderBefore??null;i._$litPart$=r=new et(e.insertBefore(M(),t),t,void 0,s??{})}return r._$AI(t),r})(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return V}}lt._$litElement$=!0,lt.finalized=!0,ct.litElementHydrateSupport?.({LitElement:lt});const dt=ct.litElementPolyfillSupport;dt?.({LitElement:lt}),(ct.litElementVersions??=[]).push("4.2.2");const pt=t=>(e,s)=>{void 0!==s?s.addInitializer(()=>{customElements.define(t,e)}):customElements.define(t,e)},ht={attribute:!0,type:String,converter:y,reflect:!1,hasChanged:_},ut=(t=ht,e,s)=>{const{kind:i,metadata:r}=s;let a=globalThis.litPropertyMetadata.get(r);if(void 0===a&&globalThis.litPropertyMetadata.set(r,a=new Map),"setter"===i&&((t=Object.create(t)).wrapped=!0),a.set(s.name,t),"accessor"===i){const{name:i}=s;return{set(s){const r=e.get.call(this);e.set.call(this,s),this.requestUpdate(i,r,t,!0,s)},init(e){return void 0!==e&&this.C(i,void 0,t,e),e}}}if("setter"===i){const{name:i}=s;return function(s){const r=this[i];e.call(this,s),this.requestUpdate(i,r,t,!0,s)}}throw Error("Unsupported decorator location: "+i)};function ft(t){return(e,s)=>"object"==typeof s?ut(t,e,s):((t,e,s)=>{const i=e.hasOwnProperty(s);return e.constructor.createProperty(s,t),i?Object.getOwnPropertyDescriptor(e,s):void 0})(t,e,s)}function gt(t){return ft({...t,state:!0,attribute:!1})}let bt=class extends lt{constructor(){super(...arguments),this.cameraEntityId="camera.precip",this.cacheBust="",this._paused=!1,this._frozenDataUrl=null,this._imgError=!1}static{this.styles=n`
    :host {
      display: block;
    }
    .radar-wrap {
      position: relative;
      width: 100%;
      max-width: 520px;
      margin: 0 auto;
      aspect-ratio: 1 / 1;
      border-radius: 12px;
      overflow: hidden;
      background: #0f172a;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.25));
    }
    img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }
    .controls {
      position: absolute;
      right: 10px;
      bottom: 10px;
      display: flex;
      gap: 6px;
    }
    button {
      background: rgba(15, 23, 42, 0.84);
      color: #f8fafc;
      border: 1px solid rgba(148, 163, 184, 0.35);
      border-radius: 999px;
      padding: 5px 12px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      backdrop-filter: blur(4px);
    }
    button:hover {
      background: rgba(30, 41, 59, 0.95);
    }
    .placeholder {
      display: flex;
      align-items: center;
      justify-content: center;
      height: 100%;
      color: #94a3b8;
      font-size: 13px;
      text-align: center;
      padding: 16px;
    }
  `}_cameraUrl(){if(!this.hass||!this.cameraEntityId.startsWith("camera."))return null;const t=this.hass.states[this.cameraEntityId];if(!t)return null;const e=t.attributes.entity_picture;if(!e||"string"!=typeof e)return null;if(!e.startsWith("/")||e.startsWith("//"))return null;const s=e.includes("?")?"&":"?";return`${e}${s}cb=${encodeURIComponent(this.cacheBust||t.last_updated||"1")}`}_togglePause(){if(this._paused)this._paused=!1,this._frozenDataUrl=null;else{const t=this.renderRoot.querySelector("img");if(t&&t.complete&&t.naturalWidth>0){const e=document.createElement("canvas");e.width=t.naturalWidth,e.height=t.naturalHeight;const s=e.getContext("2d");if(s)try{s.drawImage(t,0,0),this._frozenDataUrl=e.toDataURL("image/png")}catch{this._frozenDataUrl=null}}this._paused=!0}}render(){const t=this._cameraUrl();if(!t||this._imgError)return F`
        <div class="radar-wrap">
          <div class="placeholder">Radar imagery unavailable</div>
        </div>
      `;const e=this._paused&&this._frozenDataUrl?this._frozenDataUrl:t;return F`
      <div class="radar-wrap">
        <img
          src=${e}
          alt="Precip animated radar and forecast loop"
          @error=${()=>{this._imgError=!0}}
          @load=${()=>{this._imgError=!1}}
        />
        <div class="controls">
          <button type="button" @click=${this._togglePause}>
            ${this._paused?"▶ Play loop":"⏸ Pause"}
          </button>
        </div>
      </div>
    `}};function mt(t){if(!t)return"—";const e=new Date(t);return Number.isNaN(e.getTime())?"—":e.toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}t([ft({attribute:!1})],bt.prototype,"hass",void 0),t([ft({type:String})],bt.prototype,"cameraEntityId",void 0),t([ft({type:String})],bt.prototype,"cacheBust",void 0),t([gt()],bt.prototype,"_paused",void 0),t([gt()],bt.prototype,"_frozenDataUrl",void 0),t([gt()],bt.prototype,"_imgError",void 0),bt=t([pt("precip-radar-loop")],bt);let vt=class extends lt{constructor(){super(...arguments),this.providers=[]}static{this.styles=n`
    :host {
      display: block;
    }
    .sources-wrap {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 4px 9px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 500;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.25));
      background: var(
        --secondary-background-color,
        rgba(148, 163, 184, 0.08)
      );
      color: var(--primary-text-color, #0f172a);
    }
    .chip.agrees {
      border-color: rgba(34, 197, 94, 0.45);
    }
    .chip.disagrees {
      border-color: rgba(245, 158, 11, 0.55);
    }
    .chip.offline {
      border-color: rgba(239, 68, 68, 0.45);
      opacity: 0.8;
    }
    .badge {
      font-weight: 700;
    }
    .badge.ok {
      color: #16a34a;
    }
    .badge.no {
      color: #d97706;
    }
    .badge.off {
      color: #dc2626;
    }
    .time {
      color: var(--secondary-text-color, #64748b);
      font-size: 10px;
    }
  `}render(){return this.providers&&0!==this.providers.length?F`
      <div class="sources-wrap">
        ${this.providers.map(t=>{const e="online"!==t.status,s=e?"offline":!1===t.agrees?"disagrees":"agrees",i=e?"⚠":!1===t.agrees?"✗":"✓",r=e?"off":!1===t.agrees?"no":"ok",a=t.last_frame?mt(t.last_frame):"offline";return F`
            <span class="chip ${s}" title="${t.name}: ${e?"offline":!1===t.agrees?"disagrees":"agrees"}">
              <span class="badge ${r}">${i}</span>
              <span>${t.name}</span>
              <span class="time">· ${a}</span>
            </span>
          `})}
      </div>
    `:Z}};t([ft({attribute:!1})],vt.prototype,"providers",void 0),vt=t([pt("precip-sources-strip")],vt);let yt=class extends lt{constructor(){super(...arguments),this.timeline=[],this.etaMinutes=null,this.endTimeIso=null}static{this.styles=n`
    :host {
      display: block;
    }
    .timeline-container {
      background: var(
        --secondary-background-color,
        rgba(148, 163, 184, 0.08)
      );
      border-radius: 10px;
      padding: 10px 12px;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
    }
    .top-labels {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 11px;
      color: var(--secondary-text-color, #64748b);
      margin-bottom: 6px;
      font-weight: 500;
    }
    .bar {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(18px, 1fr));
      gap: 3px;
      height: 22px;
      align-items: stretch;
    }
    .slot {
      border-radius: 4px;
      position: relative;
      transition: transform 0.15s ease;
    }
    .slot.int-none {
      background: rgba(148, 163, 184, 0.22);
    }
    .slot.int-light {
      background: #4ade80;
    }
    .slot.int-moderate {
      background: #facc15;
    }
    .slot.int-heavy {
      background: #f97316;
    }
    .slot.int-severe {
      background: #ef4444;
    }
    .slot.now-marker {
      outline: 2px solid var(--primary-text-color, #0f172a);
      outline-offset: 1px;
    }
    .ticks {
      display: flex;
      justify-content: space-between;
      margin-top: 6px;
      font-size: 11px;
      color: var(--secondary-text-color, #64748b);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 6px;
      font-size: 10px;
      color: var(--secondary-text-color, #64748b);
    }
    .dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 2px;
      margin-right: 3px;
      vertical-align: middle;
    }
  `}render(){const t=this.timeline&&this.timeline.length>0?this.timeline.slice(0,9):Array.from({length:9},(t,e)=>({time:"",offset_min:15*e,intensity:"none",dbz:0})),e=null!==this.etaMinutes&&this.etaMinutes>0?`Arrives +${this.etaMinutes}m`:0===this.etaMinutes?"Overhead now":"Next 2 hours",s=this.endTimeIso?`Ends ~${mt(this.endTimeIso)}`:"+120m";return F`
      <div class="timeline-container">
        <div class="top-labels">
          <span>Now</span>
          <span>${e}</span>
          <span>${s}</span>
        </div>
        <div class="bar" role="list" aria-label="2-hour precipitation forecast timeline">
          ${t.map((t,e)=>{const s=["none","light","moderate","heavy","severe"].includes(t.intensity)?t.intensity:"none";return F`
              <div
                role="listitem"
                class="slot int-${s} ${0===e?"now-marker":""}"
                title="+${t.offset_min}m: ${s} (${t.dbz} dBZ)"
              ></div>
            `})}
        </div>
        <div class="ticks">
          <span>0m</span>
          <span>+30m</span>
          <span>+60m</span>
          <span>+90m</span>
          <span>+120m</span>
        </div>
        <div class="legend">
          <span><i class="dot" style="background:#4ade80"></i>Light</span>
          <span><i class="dot" style="background:#facc15"></i>Moderate</span>
          <span><i class="dot" style="background:#f97316"></i>Heavy</span>
          <span><i class="dot" style="background:#ef4444"></i>Severe</span>
        </div>
      </div>
    `}};t([ft({attribute:!1})],yt.prototype,"timeline",void 0),t([ft({type:Number})],yt.prototype,"etaMinutes",void 0),t([ft({type:String})],yt.prototype,"endTimeIso",void 0),yt=t([pt("precip-timeline-bar")],yt);let _t=class extends lt{constructor(){super(...arguments),this._config={type:"custom:precip-card"}}static{this.styles=n`
    .editor-grid {
      display: grid;
      gap: 12px;
      padding: 8px 0;
    }
    label {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 14px;
      color: var(--primary-text-color);
      gap: 12px;
    }
    input[type="text"] {
      flex: 1;
      max-width: 240px;
      padding: 6px 10px;
      border-radius: 6px;
      border: 1px solid var(--divider-color, #cbd5e1);
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
    }
    input[type="checkbox"] {
      width: 18px;
      height: 18px;
    }
  `}setConfig(t){this._config={...t}}_updateField(t,e){this._config={...this._config,[t]:e},this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:this._config},bubbles:!0,composed:!0}))}render(){return F`
      <div class="editor-grid">
        <label>
          <span>Status entity</span>
          <input
            type="text"
            .value=${this._config.entity||"sensor.precip_status"}
            @change=${t=>this._updateField("entity",t.target.value.trim()||"sensor.precip_status")}
          />
        </label>
        <label>
          <span>Compact mode (header + timeline + facts only)</span>
          <input
            type="checkbox"
            .checked=${Boolean(this._config.compact)}
            @change=${t=>this._updateField("compact",t.target.checked)}
          />
        </label>
        <label>
          <span>Show radar loop</span>
          <input
            type="checkbox"
            .checked=${!1!==this._config.show_radar}
            @change=${t=>this._updateField("show_radar",t.target.checked)}
          />
        </label>
        <label>
          <span>Show radar sources strip</span>
          <input
            type="checkbox"
            .checked=${!1!==this._config.show_sources}
            @change=${t=>this._updateField("show_sources",t.target.checked)}
          />
        </label>
      </div>
    `}};t([ft({attribute:!1})],_t.prototype,"hass",void 0),t([gt()],_t.prototype,"_config",void 0),_t=t([pt("precip-card-editor")],_t);const $t={hail:{icon:"🧊",label:"Hail"},wind:{icon:"💨",label:"Wind"},heavy_rain:{icon:"🌧️",label:"Heavy rain"},flooding:{icon:"🌊",label:"Flooding"},lightning:{icon:"⚡",label:"Lightning"},snow:{icon:"❄️",label:"Snow"},ice:{icon:"🧊",label:"Ice"},tornado:{icon:"🌪️",label:"Tornado"}};function xt(){return q`
    <svg width="36" height="36" viewBox="0 0 64 64" fill="none" aria-hidden="true">
      <path d="M18 42h24a11 11 0 0 0 1.2-21.9A15 15 0 0 0 14.5 23 10 10 0 0 0 18 42Z" fill="#38bdf8"/>
      <line x1="18" y1="47" x2="15" y2="55" stroke="#0ea5e9" stroke-width="3.5" stroke-linecap="round"/>
      <line x1="27" y1="47" x2="24" y2="55" stroke="#0ea5e9" stroke-width="3.5" stroke-linecap="round"/>
      <line x1="36" y1="47" x2="33" y2="55" stroke="#0ea5e9" stroke-width="3.5" stroke-linecap="round"/>
      <circle cx="48" cy="46" r="11" fill="#0f172a" stroke="#f8fafc" stroke-width="2.5"/>
      <polyline points="48,40 48,46 52,49" stroke="#fbbf24" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
  `}let wt=class extends lt{constructor(){super(...arguments),this.panelMode=!1,this._config={type:"custom:precip-card",compact:!1,show_radar:!0,show_sources:!0},this._expandedAlertIdx=null,this._aiExpanded=!0,this._busy=!1}static getConfigElement(){return document.createElement("precip-card-editor")}static getStubConfig(){return{type:"custom:precip-card",entity:"sensor.precip_status",compact:!1,show_radar:!0,show_sources:!0}}setConfig(t){if(!t)throw new Error("Invalid Precip card configuration");this._config={type:t.type||"custom:precip-card",entity:t.entity,compact:Boolean(t.compact),show_radar:!1!==t.show_radar,show_sources:!1!==t.show_sources}}getCardSize(){return this._config.compact?4:8}static{this.styles=n`
    :host {
      display: block;
    }
    .card {
      background: var(--ha-card-background, var(--card-background-color, #ffffff));
      color: var(--primary-text-color, #0f172a);
      border-radius: var(--ha-card-border-radius, 14px);
      border: 1px solid var(--ha-card-border-color, var(--divider-color, rgba(148, 163, 184, 0.22)));
      box-shadow: var(--ha-card-box-shadow, none);
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 14px;
      box-sizing: border-box;
    }
    .header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }
    .brand-status {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }
    .status-title {
      font-size: 20px;
      font-weight: 700;
      line-height: 1.2;
      margin: 0;
    }
    .status-sub {
      font-size: 12px;
      color: var(--secondary-text-color, #64748b);
      margin-top: 2px;
    }
    .sev-pill {
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      color: #ffffff;
      white-space: nowrap;
    }
    .sev-0,
    .sev-1 {
      background: #16a34a;
    }
    .sev-2 {
      background: #2563eb;
    }
    .sev-3 {
      background: #d97706;
    }
    .sev-4 {
      background: #ea580c;
    }
    .sev-5 {
      background: #dc2626;
    }
    .nws-banner {
      border-radius: 10px;
      padding: 10px 12px;
      color: #ffffff;
      cursor: pointer;
    }
    .nws-banner.warning {
      background: linear-gradient(135deg, #dc2626, #991b1b);
    }
    .nws-banner.watch {
      background: linear-gradient(135deg, #ea580c, #c2410c);
    }
    .nws-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      font-weight: 700;
      font-size: 13px;
    }
    .nws-desc {
      margin-top: 8px;
      font-size: 12px;
      line-height: 1.4;
      white-space: pre-line;
      border-top: 1px solid rgba(255, 255, 255, 0.25);
      padding-top: 8px;
    }
    .nws-link {
      display: inline-block;
      margin-top: 6px;
      color: #fef08a;
      font-weight: 600;
      text-decoration: underline;
    }
    .facts-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    @media (min-width: 600px) {
      .facts-grid {
        grid-template-columns: repeat(4, minmax(0, 1fr));
      }
    }
    .fact-tile {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.08));
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
      border-radius: 10px;
      padding: 10px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .fact-label {
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--secondary-text-color, #64748b);
      font-weight: 600;
    }
    .fact-val {
      font-size: 15px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .fact-meta {
      font-size: 11px;
      color: var(--secondary-text-color, #64748b);
    }
    .hazards-row {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .hazard-chip {
      font-size: 11px;
      font-weight: 600;
      padding: 3px 8px;
      border-radius: 999px;
      background: rgba(245, 158, 11, 0.16);
      color: var(--primary-text-color);
      border: 1px solid rgba(245, 158, 11, 0.35);
    }
    .ai-box {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.08));
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
      border-radius: 10px;
      padding: 10px 12px;
    }
    .ai-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      cursor: pointer;
      user-select: none;
      font-size: 12px;
      font-weight: 600;
      color: var(--secondary-text-color, #64748b);
    }
    .ai-headline {
      margin-top: 6px;
      font-size: 14px;
      font-weight: 600;
      line-height: 1.35;
    }
    .ai-details {
      margin-top: 4px;
      font-size: 13px;
      color: var(--secondary-text-color, #64748b);
      line-height: 1.4;
    }
    .footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      padding-top: 6px;
      border-top: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
      font-size: 12px;
      color: var(--secondary-text-color, #64748b);
    }
    .btn-row {
      display: flex;
      gap: 8px;
    }
    button.action-btn {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.12));
      color: var(--primary-text-color, #0f172a);
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.3));
      border-radius: 8px;
      padding: 6px 12px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }
    button.action-btn:hover {
      border-color: var(--primary-color, #0ea5e9);
    }
    button.action-btn:disabled {
      opacity: 0.5;
      cursor: default;
    }
    .compass-arrow {
      display: inline-block;
      font-size: 15px;
      line-height: 1;
    }
  `}_findStatusEntity(){if(!this.hass)return;if(this._config.entity&&this.hass.states[this._config.entity])return this.hass.states[this._config.entity];if(this.hass.states["sensor.precip_status"])return this.hass.states["sensor.precip_status"];const t=Object.keys(this.hass.states).find(t=>t.startsWith("sensor.precip_")&&t.endsWith("_status"));return t?this.hass.states[t]:void 0}_statusBannerText(t,e){const s="snow"===e.precip_type?"Snow":"freezing_rain"===e.precip_type?"Freezing rain":"mix"===e.precip_type?"Wintry mix":"Rain";if("raining"===t){return`${"Rain"===s?"Raining":s}${e.end_time?` · ends ~${mt(e.end_time)}`:""}`}if("approaching"===t){return`${s} in ~${e.eta??15} min`}return"All clear"}async _handleRefresh(){if(this.hass&&!this._busy){this._busy=!0;try{await this.hass.callService("precip","analyze_now",{force_ai:!1})}finally{setTimeout(()=>{this._busy=!1},1e3)}}}async _handleSnoozeToggle(t){if(this.hass&&!this._busy){this._busy=!0;try{t?await this.hass.callService("precip","unsnooze",{}):await this.hass.callService("precip","snooze",{duration:3})}finally{setTimeout(()=>{this._busy=!1},600)}}}_renderNwsBanner(t){return t&&0!==t.length?F`
      ${t.map((t,e)=>{const s=Boolean(t.is_warning||t.event&&t.event.toLowerCase().includes("warning")),i=this._expandedAlertIdx===e||this.panelMode,r=function(t){if(!t||"string"!=typeof t)return null;try{const e=new URL(t),s=e.hostname.toLowerCase();if("https:"===e.protocol&&("weather.gov"===s||s.endsWith(".weather.gov")))return e.toString()}catch{return null}return null}(t.url),a=t.expires?`Expires ${mt(t.expires)}`:"";return F`
          <div
            class="nws-banner ${s?"warning":"watch"}"
            @click=${()=>{this._expandedAlertIdx=this._expandedAlertIdx===e?null:e}}
          >
            <div class="nws-top">
              <span>🚨 ${t.event}</span>
              <span>${a} ${i?"▴":"▾"}</span>
            </div>
            ${i?F`
                  <div class="nws-desc">
                    <div>${t.headline}</div>
                    ${t.description?F`<div>${t.description}</div>`:Z}
                    ${r?F`
                          <a
                            class="nws-link"
                            href=${r}
                            target="_blank"
                            rel="noopener noreferrer"
                            @click=${t=>t.stopPropagation()}
                          >
                            NWS Official Bulletin ↗
                          </a>
                        `:Z}
                  </div>
                `:Z}
          </div>
        `})}
    `:Z}render(){const t=this._findStatusEntity();if(!t)return F`
        <div class="card">
          <div class="header">
            <div class="brand-status">
              ${xt()}
              <div>
                <h2 class="status-title">Precip</h2>
                <div class="status-sub">Entity sensor.precip_status not found</div>
              </div>
            </div>
          </div>
        </div>
      `;const e=t.state||"clear",s=t.attributes||{},i=Math.max(0,Math.min(5,Number(s.severity??0))),r=s.severity_label||"None/Trace",a=Boolean(this._config.compact)&&!this.panelMode,n=(!1!==this._config.show_radar||this.panelMode)&&!a,o=(!1!==this._config.show_sources||this.panelMode)&&!a,c=Boolean(s.snoozed_until),l=s.hazards||[],d=s.motion_bearing,p=null!=d&&Number.isFinite(Number(d))?Number(d):null,h=s.ai,u=h&&!h.enabled?"AI disabled (deterministic mode)":h&&h.used&&h.model?`${h.model} · ${mt(h.analyzed_at)}`:"Deterministic radar analysis · AI idle";return F`
      <div class="card">
        <!-- 1. Header -->
        <div class="header">
          <div class="brand-status">
            ${xt()}
            <div>
              <h2 class="status-title">${this._statusBannerText(e,s)}</h2>
              <div class="status-sub">
                ${c?`Snoozed until ${mt(s.snoozed_until)}`:s.headline||"Radar monitoring active"}
              </div>
            </div>
          </div>
          <span class="sev-pill sev-${i}">${i}/5 ${r}</span>
        </div>

        <!-- 2. NWS Banner -->
        ${this._renderNwsBanner(s.nws_alerts||[])}

        <!-- 3. Radar Loop -->
        ${n?F`
              <precip-radar-loop
                .hass=${this.hass}
                .cameraEntityId=${s.camera_entity_id||"camera.precip"}
                .cacheBust=${s.last_update||t.last_updated||""}
              ></precip-radar-loop>
            `:Z}

        <!-- 4. 2-Hour Timeline -->
        <precip-timeline-bar
          .timeline=${s.forecast_timeline||[]}
          .etaMinutes=${s.eta??null}
          .endTimeIso=${s.end_time??null}
        ></precip-timeline-bar>

        <!-- 5. Key Facts -->
        <div class="facts-grid">
          <div class="fact-tile">
            <span class="fact-label">${"raining"===e?"Est. End":"ETA"}</span>
            <span class="fact-val">
              ${"raining"===e?s.end_time?`~${mt(s.end_time)}`:"Ending soon":null!==s.eta&&void 0!==s.eta?`~${s.eta} min`:"None"}
            </span>
            <span class="fact-meta">
              ${s.end_time&&s.end_uncertainty_min?`±${s.end_uncertainty_min} min`:"Within alert radius"}
            </span>
          </div>

          <div class="fact-tile">
            <span class="fact-label">Severity</span>
            <span class="fact-val">${i}/5 ${r}</span>
            <span class="fact-meta">
              ${s.trend?`Trend: ${s.trend}`:"Path peak"}
            </span>
          </div>

          <div class="fact-tile">
            <span class="fact-label">Motion</span>
            <span class="fact-val">
              ${null!==p?F`
                    <span
                      class="compass-arrow"
                      style="transform: rotate(${p}deg)"
                      aria-hidden="true"
                      >↑</span
                    >
                  `:Z}
              <span>${s.motion||"Stationary"}</span>
            </span>
            <span class="fact-meta">
              ${null!==p?`Bearing ${Math.round(p)}°`:"No translation"}
            </span>
          </div>

          <div class="fact-tile">
            <span class="fact-label">Confidence</span>
            <span class="fact-val">${s.confidence??0}%</span>
            <span class="fact-meta">
              ${(s.providers||[]).filter(t=>"online"===t.status).length}
              sources online
            </span>
          </div>
        </div>

        ${l.length>0?F`
              <div class="hazards-row">
                ${l.map(t=>{const e=$t[t]||{icon:"⚠️",label:t};return F`
                    <span class="hazard-chip">${e.icon} ${e.label}</span>
                  `})}
              </div>
            `:Z}

        <!-- 6. AI Summary -->
        ${a?Z:F`
              <div class="ai-box">
                <div
                  class="ai-header"
                  @click=${()=>{this._aiExpanded=!this._aiExpanded}}
                >
                  <span>Forecast Summary · ${u}</span>
                  <span>${this._aiExpanded||this.panelMode?"▴":"▾"}</span>
                </div>
                ${this._aiExpanded||this.panelMode?F`
                      <div class="ai-headline">${s.headline||"All clear"}</div>
                      ${s.details?F`<div class="ai-details">${s.details}</div>`:Z}
                    `:Z}
              </div>
            `}

        <!-- 7. Sources Strip -->
        ${o?F`
              <precip-sources-strip
                .providers=${s.providers||[]}
              ></precip-sources-strip>
            `:Z}

        <!-- 8. Footer -->
        <div class="footer">
          <span>
            Updated ${mt(s.last_update)} · next
            ${mt(s.next_update)}
          </span>
          <div class="btn-row">
            <button
              type="button"
              class="action-btn"
              ?disabled=${this._busy}
              @click=${this._handleRefresh}
            >
              ↻ Refresh
            </button>
            <button
              type="button"
              class="action-btn"
              ?disabled=${this._busy}
              @click=${()=>this._handleSnoozeToggle(c)}
            >
              ${c?"🔔 Unsnooze":"🔕 Snooze this storm"}
            </button>
          </div>
        </div>
      </div>
    `}};t([ft({attribute:!1})],wt.prototype,"hass",void 0),t([ft({type:Boolean})],wt.prototype,"panelMode",void 0),t([gt()],wt.prototype,"_config",void 0),t([gt()],wt.prototype,"_expandedAlertIdx",void 0),t([gt()],wt.prototype,"_aiExpanded",void 0),t([gt()],wt.prototype,"_busy",void 0),wt=t([pt("precip-card")],wt);let At=class extends lt{constructor(){super(...arguments),this.narrow=!1}static{this.styles=n`
    :host {
      display: block;
      min-height: 100vh;
      background: var(--primary-background-color, #f8fafc);
      color: var(--primary-text-color, #0f172a);
      box-sizing: border-box;
    }
    .topbar {
      display: flex;
      align-items: center;
      gap: 12px;
      height: 56px;
      padding: 0 16px;
      background: var(--app-header-background-color, var(--card-background-color, #ffffff));
      color: var(--app-header-text-color, var(--primary-text-color, #0f172a));
      border-bottom: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
    }
    .topbar h1 {
      font-size: 18px;
      font-weight: 600;
      margin: 0;
    }
    .menu-btn {
      background: transparent;
      border: none;
      color: inherit;
      font-size: 20px;
      cursor: pointer;
      padding: 6px;
      border-radius: 6px;
    }
    .panel-body {
      max-width: 920px;
      margin: 0 auto;
      padding: 16px;
    }
  `}_toggleSidebar(){this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:!0,composed:!0}))}render(){return F`
      <div class="topbar">
        ${this.narrow?F`
              <button
                type="button"
                class="menu-btn"
                aria-label="Open sidebar"
                @click=${this._toggleSidebar}
              >
                ☰
              </button>
            `:Z}
        <h1>Precip — Radar Nowcast</h1>
      </div>
      <div class="panel-body">
        <precip-card .hass=${this.hass} .panelMode=${!0}></precip-card>
      </div>
    `}};t([ft({attribute:!1})],At.prototype,"hass",void 0),t([ft({type:Boolean})],At.prototype,"narrow",void 0),At=t([pt("precip-panel")],At),window.customCards=window.customCards||[],window.customCards.some(t=>"precip-card"===t.type)||window.customCards.push({type:"precip-card",name:"Precip Radar Nowcast",description:"Multi-radar precipitation nowcast, ETA timeline, severity pill, and AI storm summary.",preview:!0,documentationURL:"https://github.com/jray222/precip"});export{wt as PrecipCard,At as PrecipPanel};
