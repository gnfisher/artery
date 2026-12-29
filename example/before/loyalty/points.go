package loyalty

import "example.com/cafe/orders"

// Points gives one point for each whole unit of currency spent.
func Points(sale orders.Order) int {
	return sale.Total() / 100
}
