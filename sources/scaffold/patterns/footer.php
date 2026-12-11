<?php
/**
 * Title: Pied de page
 * Slug: {{PROJECT_TEXT_DOMAIN}}/footer
 * Categories: featured
 * Description: Le pied de page du site.
 *
 * @package {{PROJECT_SLUG}}
 */

?>
<!-- wp:group {"tagName":"footer","layout":{"type":"constrained"},"style":{"spacing":{"padding":{"top":"var:preset|spacing|70","bottom":"var:preset|spacing|70"},"color":{"background":"var:preset|color|surface"}}}} -->
<footer class="wp-block-group" style="padding-top:var(--wp--preset--spacing--70);padding-bottom:var(--wp--preset--spacing--70)"><!-- wp:site-title {"level":0} /-->

<!-- wp:paragraph {"fontSize":"small"} -->
<p class="has-small-font-size"><?php echo esc_html( __( 'Fièrement propulsé par WordPress.', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></p>
<!-- /wp:paragraph --></footer>
<!-- /wp:group -->
