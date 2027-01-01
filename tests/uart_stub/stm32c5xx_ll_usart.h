/* SPDX-License-Identifier: MIT */
#include "mx_system.h"
#define LL_USART_Enable(u) (stub.enabled = stub.allow)
#define LL_USART_Disable(u) (stub.enabled = 0)
#define LL_USART_IsEnabled(u) (stub.enabled)
#define LL_USART_IsActiveFlag_TEACK(u) (stub.te && stub.polls >= 3)
#define LL_USART_IsActiveFlag_REACK(u) (stub.re && stub.polls >= 3)
#define LL_USART_EnableIT_RXNE_RXFNE(u) do { \
    stub.premature = !(stub.enabled && stub.te && stub.re && stub.polls >= 3); \
    stub.rx_irq = 1; \
} while (0)
#define LL_USART_IsActiveFlag_ORE(u) 0
#define LL_USART_IsActiveFlag_FE(u) 0
#define LL_USART_IsActiveFlag_NE(u) 0
#define LL_USART_IsActiveFlag_RXNE_RXFNE(u) (stub.rx_irq && stub.has_byte)
#define LL_USART_ReceiveData8(u) (stub.input)
#define LL_USART_IsEnabledIT_TXE_TXFNF(u) (stub.tx_irq)
#define LL_USART_IsActiveFlag_TXE_TXFNF(u) 1
#define LL_USART_TransmitData8(u, data) (stub.sent[stub.count++] = (data))
#define LL_USART_EnableIT_TXE_TXFNF(u) (stub.tx_irq = 1)
#define LL_USART_DisableIT_TXE_TXFNF(u) (stub.tx_irq = 0)
