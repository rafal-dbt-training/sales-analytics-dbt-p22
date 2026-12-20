{% docs sales_business_rules %}
Keep COMPLETE orders only, because cancellations do not represent sales.
Require a customer in the dimension to assign a region.
Include zero amounts and exclude negative amounts, since refunds are separate events.
{% enddocs %}
