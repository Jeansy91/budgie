/** What differs between the merchant kinds (Amazon, PayPal) in the UI. */
import type { MessageKey } from '#lib/i18n/index.svelte.ts';
import type { MerchantKind } from '#lib/types.ts';

export interface MerchantKindInfo {
	/** Brand name, the same in every language (the backend uses it as default name) */
	name: string;
	/** Default match pattern of a new merchant account (the backend applies the same default) */
	defaultPattern: string;
	/** Where the user gets the file to upload */
	exportUrl: string;
	/** Headline of the order section of a transaction linked to this kind only */
	sectionTitleKey: MessageKey;
	/** How a link that is neither manual nor by amount was found */
	referenceHintKey: MessageKey;
	/** Whether orders come with their items, so that missing ones are worth a note */
	listsItems: boolean;
}

export const MERCHANT_KIND_INFO: Record<MerchantKind, MerchantKindInfo> = {
	amazon: {
		name: 'Amazon',
		defaultPattern: 'amazon|amzn',
		exportUrl: 'https://www.amazon.de/hz/privacy-central/data-requests/preview.html',
		sectionTitleKey: 'orders.title',
		referenceHintKey: 'orders.methodNumber',
		listsItems: true
	},
	paypal: {
		name: 'PayPal',
		defaultPattern: 'paypal',
		exportUrl: 'https://www.paypal.com/myaccount/transactions/',
		sectionTitleKey: 'orders.titlePaypal',
		referenceHintKey: 'orders.methodReference',
		listsItems: false
	}
};

/** All kinds, in the order they are offered */
export const MERCHANT_KINDS = Object.keys(MERCHANT_KIND_INFO) as MerchantKind[];
